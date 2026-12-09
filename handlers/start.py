# handlers/start.py
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from utils import upsert_user

router = Router()

@router.message(CommandStart())
async def start(message: Message):
    upsert_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    await message.answer("Привет! Ты в базе.")