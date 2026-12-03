"""General HBot agent: retrieve hospital documents only when needed."""
import json
import re
from langchain_core.messages import SystemMessage, HumanMessage
from agents.llm import llm
from agents.faq import answer as faq_answer


def answer(query: str) -> str:
    judge = llm().invoke([
        SystemMessage(content=(
            'Decide if the user needs verified facts from the hospital FAQ PDF. '
            'Return ONLY JSON {"retrieve":true} or {"retrieve":false}. '
            'True for hospital location, address, contact, fees, policies, hours, '
            'insurance, facilities, hospital-specific facts. False for greetings, '
            'thanks, and general knowledge. When unsure about a hospital fact, true.'
        )), HumanMessage(content=query)
    ])
    raw = re.sub(r'^```(?:json)?\s*|\s*```$', '', str(judge.content).strip(), flags=re.I)
    try:
        retrieve = json.loads(raw).get('retrieve', True) is True
    except (ValueError, AttributeError):
        retrieve = True
    if retrieve:
        try:
            return faq_answer(query)
        except Exception:
            return ('I cannot access the hospital FAQ database right now. '
                    'Please try again later. I do not want to guess hospital-specific information.')
    reply = llm().invoke([
        SystemMessage(content=(
            'You are HBot, a concise, friendly hospital assistant. Answer greetings '
            'and general questions naturally. Never invent hospital addresses, fees, '
            'opening hours, doctor availability, or appointment confirmations. '
            'Do not diagnose or prescribe. For urgent symptoms, recommend emergency care.'
        )), HumanMessage(content=query)
    ])
    return str(reply.content).strip()
