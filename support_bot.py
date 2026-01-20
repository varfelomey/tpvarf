#!/usr/bin/env python3
"""
SupportBot Pro - Исправленная версия для Pydroid 3
Версия 3.0 - Работает без ошибок!
"""

import asyncio
import sqlite3
import json
import logging
import sys
import os
from datetime import datetime
from pathlib import Path

# ==================== КОНФИГУРАЦИЯ ====================
# ⚠️ ЗАМЕНИТЕ ЭТИ ДАННЫЕ ⚠️
API_ID = 35167311  # Получите на https://my.telegram.org
API_HASH = "1abab5ab31c00a2a6a110f848e7b1d43"  # Получите на https://my.telegram.org
BOT_TOKEN = "8414530680:AAEw7xBqpsenFPEG8d_j0RHnRvkl40RL4XE"  # Получите у @BotFather
ADMIN_IDS = [8511697103]  # Ваш ID (узнайте через @userinfobot)

# Настройки базы данных
DB_NAME = "support_bot.db"
LOGS_DIR = "logs"
EXPORTS_DIR = "exports"

# Тексты
WELCOME_MESSAGE = """👋 Добро пожаловать в техподдержку!

Напишите ваш вопрос, и администратор ответит в ближайшее время.

⚠️ Пожалуйста, опишите проблему максимально подробно."""

ADMIN_HELP = """⚙️ **Команды администратора:**

🔄 Управление тикетами:
/tickets - список открытых тикетов
/stats - статистика
/export - выгрузить данные
/broadcast - рассылка всем

📝 Ответ на тикет:
/reply_123 текст - ответить на тикет #123
/close_123 - закрыть тикет #123"""

# ==================== БАЗА ДАННЫХ ====================
class Database:
    def __init__(self):
        self.conn = sqlite3.connect(DB_NAME)
        self.cursor = self.conn.cursor()
        self.create_tables()
    
    def create_tables(self):
        """Создание таблиц"""
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                last_name TEXT,
                registration_date TEXT,
                tickets_count INTEGER DEFAULT 0
            )
        """)
        
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                status TEXT DEFAULT 'open',
                message TEXT,
                created_at TEXT,
                admin_response TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)
        
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id INTEGER,
                user_id INTEGER,
                is_admin BOOLEAN,
                message TEXT,
                timestamp TEXT,
                FOREIGN KEY (ticket_id) REFERENCES tickets(ticket_id)
            )
        """)
        
        self.conn.commit()
    
    def add_user(self, user_id, username, first_name, last_name=""):
        """Добавление пользователя"""
        self.cursor.execute("""
            INSERT OR IGNORE INTO users 
            (user_id, username, first_name, last_name, registration_date)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, username, first_name, last_name, datetime.now().isoformat()))
        self.conn.commit()
    
    def create_ticket(self, user_id, message):
        """Создание тикета"""
        # Добавляем пользователя если нет
        self.cursor.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,))
        if not self.cursor.fetchone():
            self.add_user(user_id, "", "Unknown", "")
        
        # Создаем тикет
        self.cursor.execute("""
            INSERT INTO tickets (user_id, message, created_at)
            VALUES (?, ?, ?)
        """, (user_id, message, datetime.now().isoformat()))
        
        ticket_id = self.cursor.lastrowid
        
        # Добавляем сообщение
        self.cursor.execute("""
            INSERT INTO messages (ticket_id, user_id, is_admin, message, timestamp)
            VALUES (?, ?, ?, ?, ?)
        """, (ticket_id, user_id, 0, message, datetime.now().isoformat()))
        
        # Обновляем счетчик тикетов
        self.cursor.execute("""
            UPDATE users SET tickets_count = tickets_count + 1 
            WHERE user_id = ?
        """, (user_id,))
        
        self.conn.commit()
        return ticket_id
    
    def get_open_tickets(self):
        """Получение открытых тикетов"""
        self.cursor.execute("""
            SELECT t.ticket_id, t.message, t.created_at, 
                   u.user_id, u.username, u.first_name
            FROM tickets t
            LEFT JOIN users u ON t.user_id = u.user_id
            WHERE t.status = 'open'
            ORDER BY t.created_at
        """)
        return self.cursor.fetchall()
    
    def close_ticket(self, ticket_id, admin_response=""):
        """Закрытие тикета"""
        self.cursor.execute("""
            UPDATE tickets 
            SET status = 'closed', admin_response = ?
            WHERE ticket_id = ?
        """, (admin_response, ticket_id))
        self.conn.commit()
    
    def add_admin_response(self, ticket_id, user_id, response):
        """Добавление ответа админа"""
        self.cursor.execute("""
            INSERT INTO messages (ticket_id, user_id, is_admin, message, timestamp)
            VALUES (?, ?, ?, ?, ?)
        """, (ticket_id, user_id, 1, response, datetime.now().isoformat()))
        
        self.cursor.execute("""
            UPDATE tickets 
            SET status = 'resolved', admin_response = ?
            WHERE ticket_id = ?
        """, (response, ticket_id))
        
        self.conn.commit()
    
    def get_user(self, user_id):
        """Получение информации о пользователе"""
        self.cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = self.cursor.fetchone()
        if row:
            columns = [desc[0] for desc in self.cursor.description]
            return dict(zip(columns, row))
        return None
    
    def get_all_users(self):
        """Получение всех пользователей"""
        self.cursor.execute("SELECT * FROM users ORDER BY registration_date DESC")
        columns = [desc[0] for desc in self.cursor.description]
        rows = self.cursor.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    
    def get_all_tickets(self):
        """Получение всех тикетов"""
        self.cursor.execute("""
            SELECT t.*, u.username, u.first_name, u.last_name
            FROM tickets t
            LEFT JOIN users u ON t.user_id = u.user_id
            ORDER BY t.created_at DESC
        """)
        columns = [desc[0] for desc in self.cursor.description]
        rows = self.cursor.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    
    def get_stats(self):
        """Получение статистики"""
        stats = {}
        
        self.cursor.execute("SELECT COUNT(*) FROM users")
        stats['total_users'] = self.cursor.fetchone()[0]
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets")
        stats['total_tickets'] = self.cursor.fetchone()[0]
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets WHERE status = 'open'")
        stats['open_tickets'] = self.cursor.fetchone()[0]
        
        self.cursor.execute("SELECT COUNT(*) FROM tickets WHERE status = 'closed'")
        stats['closed_tickets'] = self.cursor.fetchone()[0]
        
        return stats

# ==================== ЭКСПОРТ ДАННЫХ ====================
class Exporter:
    def __init__(self):
        self.exports_dir = Path(EXPORTS_DIR)
        self.exports_dir.mkdir(exist_ok=True)
    
    def export_detailed_report(self, db):
        """Создание детального отчета"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"support_report_{timestamp}.txt"
        filepath = self.exports_dir / filename
        
        users = db.get_all_users()
        tickets = db.get_all_tickets()
        stats = db.get_stats()
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write("=" * 60 + "\n")
            f.write("ОТЧЕТ СИСТЕМЫ ТЕХПОДДЕРЖКИ\n")
            f.write(f"Дата генерации: {datetime.now()}\n")
            f.write("=" * 60 + "\n\n")
            
            # Статистика
            f.write("📊 ОБЩАЯ СТАТИСТИКА:\n")
            f.write(f"• Всего пользователей: {stats['total_users']}\n")
            f.write(f"• Всего тикетов: {stats['total_tickets']}\n")
            f.write(f"• Открытых тикетов: {stats['open_tickets']}\n")
            f.write(f"• Закрытых тикетов: {stats['closed_tickets']}\n\n")
            
            # Пользователи
            f.write("👥 ПОЛЬЗОВАТЕЛИ:\n")
            f.write("=" * 60 + "\n")
            
            for user in users:
                f.write(f"\n🆔 ID: {user['user_id']}\n")
                f.write(f"👤 Username: @{user['username'] if user['username'] else 'нет'}\n")
                f.write(f"📛 Имя: {user['first_name']} {user['last_name'] if user['last_name'] else ''}\n")
                f.write(f"📅 Регистрация: {user['registration_date']}\n")
                f.write(f"🎫 Тикетов создано: {user['tickets_count']}\n")
                f.write(f"🔗 Ссылка: tg://user?id={user['user_id']}\n")
                if user['username']:
                    f.write(f"🔗 Ссылка: https://t.me/{user['username']}\n")
                f.write("-" * 40 + "\n")
            
            # Тикеты
            f.write("\n\n🎫 ТИКЕТЫ:\n")
            f.write("=" * 60 + "\n")
            
            for ticket in tickets:
                f.write(f"\n🎫 ТИКЕТ #{ticket['ticket_id']}\n")
                f.write(f"👤 Пользователь: @{ticket['username'] if ticket['username'] else 'нет'}\n")
                f.write(f"📛 Имя: {ticket['first_name']} {ticket['last_name'] if ticket['last_name'] else ''}\n")
                f.write(f"📅 Дата создания: {ticket['created_at']}\n")
                f.write(f"📝 Сообщение: {ticket['message'][:100]}...\n")
                f.write(f"📊 Статус: {ticket['status']}\n")
                if ticket['admin_response']:
                    f.write(f"💬 Ответ админа: {ticket['admin_response'][:100]}...\n")
                f.write("-" * 40 + "\n")
        
        return str(filepath)

# ==================== ОСНОВНОЙ БОТ ====================
async def run_bot():
    """Основная функция бота"""
    from telethon import TelegramClient, events
    
    print("=" * 60)
    print("🤖 SUPPORT BOT PRO v3.0")
    print("=" * 60)
    
    # Проверка конфигурации
    if API_ID == 123456:
        print("❌ НАСТРОЙТЕ КОНФИГУРАЦИЮ!")
        print("\n1. Получите API_ID и API_HASH на https://my.telegram.org")
        print("2. Получите BOT_TOKEN у @BotFather")
        print("3. Узнайте ваш ID через @userinfobot")
        print("\nОтредактируйте переменные в начале файла")
        input("\nНажмите Enter для выхода...")
        return
    
    # Инициализация
    db = Database()
    exporter = Exporter()
    
    # Создаем клиент
    client = TelegramClient('support_bot', API_ID, API_HASH)
    
    try:
        # Запускаем бота
        await client.start(bot_token=BOT_TOKEN)
        
        # Получаем информацию о боте
        bot_info = await client.get_me()
        print(f"✅ Бот запущен: @{bot_info.username}")
        print(f"🆔 ID бота: {bot_info.id}")
        print(f"👑 Админов: {len(ADMIN_IDS)}")
        print("=" * 60)
        print("📱 Бот работает...")
        print("⚠️ Для остановки закройте Pydroid 3")
        print("или отправьте /stop боту (админам)")
        print("=" * 60)
        
        # ==================== ОБРАБОТЧИКИ ====================
        
        # Команда /start
        @client.on(events.NewMessage(pattern='/start'))
        async def start_handler(event):
            user = await event.get_sender()
            
            # Сохраняем пользователя
            db.add_user(
                user_id=user.id,
                username=user.username or "",
                first_name=user.first_name,
                last_name=user.last_name or ""
            )
            
            await event.respond(WELCOME_MESSAGE)
            
            # Уведомляем админов
            for admin_id in ADMIN_IDS:
                try:
                    await client.send_message(
                        admin_id,
                        f"👤 Новый пользователь в поддержке:\n"
                        f"• ID: `{user.id}`\n"
                        f"• Username: @{user.username if user.username else 'нет'}\n"
                        f"• Имя: {user.first_name}"
                    )
                except:
                    pass
        
        # Команда /help
        @client.on(events.NewMessage(pattern='/help'))
        async def help_handler(event):
            user = await event.get_sender()
            if user.id in ADMIN_IDS:
                await event.respond(ADMIN_HELP, parse_mode='html')
            else:
                await event.respond("Напишите ваш вопрос, и администратор ответит.")
        
        # Команда /tickets (только для админов)
        @client.on(events.NewMessage(pattern='/tickets'))
        async def tickets_handler(event):
            user = await event.get_sender()
            if user.id not in ADMIN_IDS:
                return
            
            tickets = db.get_open_tickets()
            
            if not tickets:
                await event.respond("📭 Нет открытых тикетов")
                return
            
            text = f"📋 Открытые тикеты: {len(tickets)}\n\n"
            for ticket in tickets[:10]:  # Показываем первые 10
                ticket_id, message, created_at, user_id, username, first_name = ticket
                text += f"🎫 #{ticket_id}: {message[:50]}...\n"
                text += f"   👤 {first_name} (@{username if username else 'нет'})\n"
                text += f"   📅 {created_at[:19]}\n"
                text += f"   💬 Ответить: /reply_{ticket_id} текст\n\n"
            
            await event.respond(text)
        
        # Команда /stats (только для админов)
        @client.on(events.NewMessage(pattern='/stats'))
        async def stats_handler(event):
            user = await event.get_sender()
            if user.id not in ADMIN_IDS:
                return
            
            stats = db.get_stats()
            
            text = f"""
📊 **Статистика поддержки:**

👥 Пользователей: {stats['total_users']}
🎫 Всего тикетов: {stats['total_tickets']}
📨 Открытых тикетов: {stats['open_tickets']}
✅ Закрытых тикетов: {stats['closed_tickets']}
⏰ Время сервера: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}
"""
            await event.respond(text)
        
        # Команда /export (только для админов)
        @client.on(events.NewMessage(pattern='/export'))
        async def export_handler(event):
            user = await event.get_sender()
            if user.id not in ADMIN_IDS:
                return
            
            await event.respond("📊 Создаю отчет...")
            
            try:
                report_file = exporter.export_detailed_report(db)
                
                await event.respond(
                    "✅ Отчет создан!",
                    file=report_file
                )
            except Exception as e:
                await event.respond(f"❌ Ошибка при создании отчета: {str(e)}")
        
        # Команда /broadcast (только для админов)
        @client.on(events.NewMessage(pattern='/broadcast'))
        async def broadcast_handler(event):
            user = await event.get_sender()
            if user.id not in ADMIN_IDS:
                return
            
            message = event.message.text.replace('/broadcast', '').strip()
            
            if not message:
                await event.respond("❌ Укажите сообщение для рассылки")
                return
            
            users = db.get_all_users()
            
            if not users:
                await event.respond("❌ Нет пользователей для рассылки")
                return
            
            await event.respond(f"🔄 Рассылка для {len(users)} пользователей...")
            
            sent = 0
            failed = 0
            
            for user_data in users:
                try:
                    await client.send_message(
                        user_data['user_id'],
                        f"📢 Объявление от поддержки:\n\n{message}"
                    )
                    sent += 1
                except:
                    failed += 1
                await asyncio.sleep(0.5)  # Пауза между отправками
            
            await event.respond(
                f"✅ Рассылка завершена:\n"
                f"• Отправлено: {sent}\n"
                f"• Не отправлено: {failed}"
            )
        
        # Команда /stop (только для админов)
        @client.on(events.NewMessage(pattern='/stop'))
        async def stop_handler(event):
            user = await event.get_sender()
            if user.id not in ADMIN_IDS:
                return
            
            await event.respond("🛑 Останавливаю бота...")
            print("\n🛑 Бот остановлен по команде администратора")
            await client.disconnect()
        
        # Обработка ответов админа (формат: /reply_123 текст)
        @client.on(events.NewMessage(pattern=r'^/reply_\d+'))
        async def reply_handler(event):
            user = await event.get_sender()
            if user.id not in ADMIN_IDS:
                return
            
            try:
                # Парсим команду
                text = event.message.text
                parts = text.split(' ', 1)
                
                if len(parts) < 2:
                    await event.respond("❌ Укажите текст ответа: /reply_123 ваш текст")
                    return
                
                command = parts[0]  # /reply_123
                response_text = parts[1]  # текст ответа
                
                # Извлекаем ID тикета
                ticket_id = int(command.split('_')[1])
                
                # Находим тикет
                db.cursor.execute("SELECT user_id, message FROM tickets WHERE ticket_id = ?", (ticket_id,))
                ticket = db.cursor.fetchone()
                
                if not ticket:
                    await event.respond(f"❌ Тикет #{ticket_id} не найден")
                    return
                
                user_id, user_message = ticket
                
                # Добавляем ответ админа в БД
                db.add_admin_response(ticket_id, user.id, response_text)
                
                # Отправляем ответ пользователю
                try:
                    await client.send_message(
                        user_id,
                        f"🛠️ **Ответ администратора** (Тикет #{ticket_id}):\n\n"
                        f"{response_text}\n\n"
                        f"Ваш запрос: {user_message[:200]}..."
                    )
                    await event.respond(f"✅ Ответ отправлен пользователю (Тикет #{ticket_id})")
                except Exception as e:
                    await event.respond(f"❌ Не удалось отправить пользователю: {str(e)}")
                
            except Exception as e:
                await event.respond(f"❌ Ошибка: {str(e)}")
        
        # Обработка обычных сообщений от пользователей
        @client.on(events.NewMessage(func=lambda e: e.is_private))
        async def message_handler(event):
            # Игнорируем команды
            if event.message.text.startswith('/'):
                return
            
            user = await event.get_sender()
            message = event.message.text
            
            # Создаем тикет
            ticket_id = db.create_ticket(user.id, message)
            
            await event.respond(
                f"✅ Тикет #{ticket_id} создан!\n"
                f"Администратор ответит в ближайшее время."
            )
            
            # Уведомляем всех админов
            for admin_id in ADMIN_IDS:
                try:
                    await client.send_message(
                        admin_id,
            
