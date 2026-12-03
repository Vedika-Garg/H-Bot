from langchain_core.messages import SystemMessage,HumanMessage
from agents.tools import call
from agents.llm import llm
def answer(query):
 departments=call('GET','/departments/')
 doctors=call('GET','/doctors/')
 # Live availability is fetched from the slot API, never inferred from the PDF.
 slots=call('GET','/slots/available')
 context={'departments':departments,'doctors':doctors,'available_slots':slots}
 system=('You are a doctor directory and department-navigation agent. Use ONLY the supplied REST API data for doctor names, qualifications, fees, schedules and slot IDs. '
 'When symptoms are described, suggest an appropriate department cautiously without diagnosing or prescribing. For emergencies such as severe chest pain, trouble breathing, stroke signs or heavy bleeding, recommend immediate emergency care. '
 'Do not invent doctors or appointment availability. Offer concise next steps.')
 return str(llm().invoke([SystemMessage(content=system),HumanMessage(content=f'API DATA: {context}\nUSER: {query}')]).content)
