import time
import math

from celery_app import celery_app

@celery_app.task(name="tasks.somar")
def calcular_soma(a: int, b: int) -> int:
    time.sleep(3)
    return a + b


@celery_app.task(name="tasks.fatorial")
def calcular_fatorial(a: int):
    time.sleep(3)

    if a < 0:
        raise ValueError("Numero negativo nao permitido!")

    return math.factorial(a)
