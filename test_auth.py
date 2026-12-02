

from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_autenticacao_sucesso():
    response = client.get("/tarefa",auth=("gustavo@gmail.com", "1234"))

    assert response.status_code == 200


def test_autenticacao_falha():
    response = client.get("/tarefa",auth=("email_errado@gmail.com", "senha_errada"))

    assert response.status_code == 401
    assert response.json() == {"detail": "Usuario ou senha incoreta"}

