import os
from dotenv import load_dotenv
load_dotenv()
def llm():
 provider=os.getenv('LLM_PROVIDER','groq').lower()
 if provider=='groq':
  from langchain_groq import ChatGroq
  return ChatGroq(model=os.getenv('GROQ_MODEL','openai/gpt-oss-20b'),api_key=os.environ['GROQ_API_KEY'],temperature=0)
 if provider=='gemini':
  from langchain_google_genai import ChatGoogleGenerativeAI
  return ChatGoogleGenerativeAI(model=os.getenv('GEMINI_MODEL','gemini-2.5-flash'),google_api_key=os.environ['GOOGLE_API_KEY'],temperature=0)
 raise ValueError('LLM_PROVIDER must be groq or gemini')
