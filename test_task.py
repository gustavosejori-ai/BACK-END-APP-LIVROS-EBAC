from tasks import calcular_soma, calcular_fatorial

def test_calcular_soma():
    assert calcular_soma(20,30) == 50

def test_calcular_fatorial_positivo():
    assert calcular_fatorial(5) == 120

def test_calcular_fatorial_zero():
    assert calcular_fatorial(0) == 1

# Escolhi nao usar o Mock nessa licao pois o exercicio qier testar diretamente a logica das minhas tasks, logo nao preciso simular nenhuma dependencia externa, oq seria o caso para o uso do Mock 