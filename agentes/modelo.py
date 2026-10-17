import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()


def obtener_modelo():
    api_key = os.getenv("OPENAI_API_KEY")
    nombre_modelo = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    if not api_key or api_key == "coloca_aqui_tu_api_key":
        raise ValueError(
            "Configura OPENAI_API_KEY en el archivo .env"
        )

    modelo = ChatOpenAI(
        model=nombre_modelo,
        temperature=0,
        api_key=api_key
    )

    return modelo