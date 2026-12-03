"""LangGraph conversation state, routing and human confirmation for HBot."""
import os
import sqlite3
from functools import lru_cache
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt
from agents.llm import llm
from agents.general import answer as general_answer
from agents.appointment import process, commit


class State(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    route: str
    draft: dict
    confirmation: dict | None


def latest(state):
    for m in reversed(state.get('messages', [])):
        if isinstance(m, HumanMessage):
            return str(m.content)
    return ''


def router(state):
    message = latest(state)
    draft = state.get('draft') or {}
    response = llm().invoke([
        SystemMessage(content=(
            'You are the HBot intent router. Return EXACTLY general or appointment. '
            'appointment includes doctor/specialty discovery, doctor schedules, '
            'registration, booking, viewing, changing or cancelling appointments, '
            'and follow-ups to an ongoing appointment conversation. '
            'general includes greetings, hospital address/location, hospital fees, '
            'policies, insurance, facilities, and general questions. '
            'Use the current draft as context. If the user clearly switches to '
            'a hospital FAQ question, choose general even if a draft exists. '
            f'Current draft: {str(draft)[:1500]}'
        )), HumanMessage(content=message)
    ])
    choice = str(response.content).strip().lower()
    if choice not in ('general', 'appointment'):
        # Preserve ongoing booking context when classifier output is malformed.
        choice = 'appointment' if draft.get('action') not in (None, 'help') else 'general'
    return {'route': choice}


def general_node(state):
    return {'messages': [AIMessage(content=general_answer(latest(state)))],
            'confirmation': None}


def appointment_node(state):
    outcome = process(latest(state), state.get('draft') or {})
    return {
        'draft': outcome['draft'],
        'confirmation': outcome['confirm'],
        'messages': [AIMessage(content=outcome['answer'])]
    }


def confirmation_node(state):
    request = state['confirmation']
    decision = interrupt({
        'action': request['action'],
        'summary': request['summary'],
        'instruction': 'Type CONFIRM to proceed, or NO to decline.'
    })
    if str(decision).strip().upper() != 'CONFIRM':
        answer = 'Request declined. No appointment change was made.'
    else:
        try:
            answer = commit(state['draft'], request['action'])
        except Exception as exc:
            answer = f'I could not complete the appointment operation: {exc}'
    return {'messages': [AIMessage(content=answer)], 'draft': {}, 'confirmation': None}


@lru_cache(maxsize=1)
def graph():
    builder = StateGraph(State)
    builder.add_node('router', router)
    builder.add_node('general', general_node)
    builder.add_node('appointment', appointment_node)
    builder.add_node('confirmation', confirmation_node)
    builder.add_edge(START, 'router')
    builder.add_conditional_edges('router', lambda s: s['route'], {
        'general': 'general', 'appointment': 'appointment'
    })
    builder.add_edge('general', END)
    builder.add_conditional_edges('appointment',
                                  lambda s: 'confirmation' if s.get('confirmation') else 'end',
                                  {'confirmation': 'confirmation', 'end': END})
    builder.add_edge('confirmation', END)
    connection = sqlite3.connect(os.getenv('CHECKPOINT_DB', 'hbot_checkpoints.sqlite'),
                                 check_same_thread=False)
    return builder.compile(checkpointer=SqliteSaver(connection))


def chat(text, thread_id, resume=False):
    g = graph()
    config = {'configurable': {'thread_id': str(thread_id)}}
    snapshot = g.get_state(config)
    pending = [i.value for task in snapshot.tasks for i in task.interrupts]
    if pending:
        result = g.invoke(Command(resume=text), config=config)
    elif resume:
        return {'pending': None, 'answer': 'No appointment is waiting for confirmation.'}
    else:
        result = g.invoke({'messages': [HumanMessage(content=text)]}, config=config)
    snapshot = g.get_state(config)
    pending = [i.value for task in snapshot.tasks for i in task.interrupts]
    if pending:
        return {'pending': pending[0], 'answer': None}
    return {'pending': None, 'answer': str(result['messages'][-1].content)}
