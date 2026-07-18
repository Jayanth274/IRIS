from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from Backend.app.routes import case_routes, health
from Backend.app.middleware.error_handler import error_handler

app = FastAPI(title="IRIS Backend — Mohiddin's module")

app.include_router(case_routes.router)
app.include_router(health.router)

app.add_exception_handler(Exception, error_handler)
