
import os
import certifi
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(".env")

client = MongoClient(
    os.environ["MONGODB_URI"],
    tls=True,
    tlsCAFile=certifi.where(),
    serverSelectionTimeoutMS=15000
)

try:
    print("MongoDB:", client.admin.command("ping"))

    collection = client["hbot"]["faq_chunks"]

    print("Stored chunks:", collection.count_documents({}))

finally:
    client.close()
