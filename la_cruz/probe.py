from sources import ciencuadras, fincaraiz, metrocuadrado, construcasas, santillana
from sources.client import Client

agencies = [construcasas, santillana]
disabled = [ciencuadras, fincaraiz, metrocuadrado]
if __name__ == "__main__":
    for source in disabled + agencies:
        try:
            Client(source.host)
            print(
                source.name,
                "robots reachable",
                getattr(source, "skip", "inventory not yet checked"),
            )
        except Exception as e:
            print(source.name, "robots unavailable", type(e).__name__)
