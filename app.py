from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from typing import Optional
import secrets
import os
import redis
from tasks import (calcular_fatorial as tarefa_fatorial,calcular_soma as tarefa_soma)
import json
from fastapi import BackgroundTasks
from celery.result import AsyncResult
from celery_app import celery_app
from kafka_producer import enviar_evento
from dotenv import load_dotenv

from sqlalchemy import create_engine, Column, Integer, String, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
print("BANCO:", os.path.abspath("tarefas.db"))

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread":False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False,bind=engine)
Base = declarative_base()

app = FastAPI()

usuario = os.getenv("usuario")
senha_usuario = os.getenv("senha")

security = HTTPBasic()
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    db=0,
    decode_responses=True
)
class TarefaDB(Base):
    __tablename__ = "Tarefas"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String, index=True)
    descricao = Column(String, index=True)
    concluida = Column(Boolean, default=False)

class Tarefa(BaseModel):
    nome: str
    descricao: str
    concluida: bool = False

Base.metadata.create_all(bind=engine)

def sessao_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def autenticar_usuario(credentials:HTTPBasicCredentials = Depends(security)):
    is_username_correct = secrets.compare_digest(credentials.username, usuario)
    is_password_correct = secrets.compare_digest(credentials.password, senha_usuario)
    if not (is_username_correct and is_password_correct):
        raise HTTPException(status_code=401,detail="Usuario ou senha incoreta",headers={"WWW-Authenticate":"Basic"})

@app.get("/login")
def login(credentials: HTTPBasicCredentials = Depends(autenticar_usuario)):
    return {"message": "Autenticacao realizada com sucesso!"}

@app.get("/tarefa")
def get_tarefa(page: int = 1,size: int = 5,order_by: Optional[str] = None,db: Session = Depends(sessao_db),credentials: HTTPBasicCredentials = Depends(autenticar_usuario)):
    if page < 1 or size < 1:
        raise HTTPException(
            status_code=400,
            detail="Page e size devem ser maiores que 0"
        )
    query = db.query(TarefaDB)

    if order_by == "nome":
        query = query.order_by(TarefaDB.nome)
    elif order_by == "descricao":
        query = query.order_by(TarefaDB.descricao)
    elif order_by is not None:
        raise HTTPException(status_code=400,detail="Parametro de ordenacao invalido!" )

    tarefas = query.offset((page - 1) * size).limit(size).all()

    if not tarefas:
        return {"message": "Nao existe nenhuma tarefa!"}

    total_tarefas = db.query(TarefaDB).count()

    return {"tarefas": tarefas,"total": total_tarefas}
@app.get("/tarefas/recentes")
def listar_tarefas_recentes():
    ids = redis_client.lrange("tarefas_ids", 0, -1)
    tarefas = []

    for task_id in ids:
        resultado = AsyncResult(task_id, app=celery_app)
        tarefas.append({
            "task_id": task_id,
            "status": resultado.status,
            "resultado": resultado.result if resultado.successful() else None
        })
    return {"tarefas":tarefas}

@app.post("/calcular/soma")
def disparar_soma(a: int, b: int):
    tarefa = tarefa_soma.delay(a, b)

    redis_client.lpush("tarefas_ids", tarefa.id)
    redis_client.ltrim("tarefas_ids", 0, 49)

    return {
        "task_id": tarefa.id,
        "message": "Tarefa de soma enviada para execucao!"
    }


@app.post("/calcular/fatorial")
def disparar_fatorial(a: int):
    tarefa = tarefa_fatorial.delay(a)

    redis_client.lpush("tarefas_ids", tarefa.id)
    redis_client.ltrim("tarefas_ids", 0, 49)

    return {
        "task_id": tarefa.id,
        "message": "Tarefa de fatorial enviada para execucao!"}

@app.post("/adiciona")
def post_tarefa(tarefa:Tarefa,db:Session = Depends(sessao_db),credentials:HTTPBasicCredentials = Depends(autenticar_usuario)):
    db_tarefa = db.query(TarefaDB).filter(TarefaDB.nome == tarefa.nome).first()
    if db_tarefa:
        raise HTTPException(status_code=400, detail="Essa tarefa ja existe no banco de dados")
    db_tarefa = TarefaDB(nome=tarefa.nome,descricao=tarefa.descricao,concluida=tarefa.concluida)
    db.add(db_tarefa)
    db.commit()
    db.refresh(db_tarefa)
    enviar_evento("tarefas_eventos",{
        "acao":"criar", "tarefa":tarefa.dict()
    })
    return db_tarefa

@app.put("/atualiza/{tarefa}")
def put_tarefa(tarefa:str,db:Session = Depends(sessao_db),credentials:HTTPBasicCredentials = Depends(autenticar_usuario)):
    db_tarefa = db.query(TarefaDB).filter(TarefaDB.nome == tarefa).first()
    if not db_tarefa:
        raise HTTPException(status_code=404, detail="Essa tarefa nao existe!")
    db_tarefa.concluida = True
    db.commit()
    return {"message": "A tarefa foi atualizada com sucesso!"}

@app.delete("/deleta/{tarefa}")
def delete_tarefa(tarefa:str,db:Session = Depends(sessao_db),credentials:HTTPBasicCredentials = Depends(autenticar_usuario)):
   db_tarefa = db.query(TarefaDB).filter(TarefaDB.nome == tarefa).first()
   if not db_tarefa:
        raise HTTPException(status_code=404, detail="Tarefa nao encontrada!" )
   db.delete(db_tarefa)
   db.commit()
   return {"message":"A tarefa foi excluida com sucesso!"}

