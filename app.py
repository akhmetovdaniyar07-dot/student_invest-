from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from database import db, User, Transaction, Goal as DBGoal, Achievement
from engine import InvestEngine
from ai_logic import AlemAIAssistant
from functools import wraps
from datetime import timedelta, datetime
from dotenv import load_dotenv
import random
import os
import json
import string

# Загружаем переменные окружения из файла .env
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

# Жестко определяем путь к папке проекта
base_dir = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, template_folder=base_dir, static_folder=base_dir)

# Проверка SECRET_KEY
app.secret_key = os.getenv('SECRET_KEY')
if not app.secret_key:
    app.secret_key = 'dev_secret_key_123'

app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)
app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{os.path.join(base_dir, 'app.db')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Создаем таблицы, если их нет
with app.app_context():
    try:
        db.create_all()
        # Создание стандартных достижений
        if not Achievement.query.first():
            achievements = [
                Achievement(name="Первый шаг", description="Сделайте свою первую инвестицию", icon="🌱"),
                Achievement(name="Копилка", description="Накопите первые 1000 ₸ в портфеле", icon="💰"),
                Achievement(name="Реферал", description="Пригласите друга в приложение", icon="🤝"),
                Achievement(name="Мастер чата", description="Задайте 5 вопросов ИИ-помощнику", icon="🤖")
            ]
            db.session.add_all(achievements)
            db.session.commit()
        # Автоматическое добавление колонки category, если она отсутствует в БД
        from sqlalchemy import text, func
        with db.engine.connect() as conn:
            # Список миграций для таблиц
            migrations = [
                ('transaction', 'category', 'VARCHAR(50) DEFAULT "Прочее"'),
                ('user', 'email', 'VARCHAR(120)'),
                ('user', 'phone', 'VARCHAR(20)'),
                ('user', 'selected_goal', 'VARCHAR(50)'),
                ('user', 'onboarding_completed', 'BOOLEAN DEFAULT 0')
            ]
            for table, column, type in migrations:
                try:
                    conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN {column} {type}'))
                    conn.commit()
                except Exception: pass 
    except Exception as e:
        print(f"DB Error: {e}")

openai_api_key = os.getenv("OPENAI_API_KEY")
if not openai_api_key:
    print("CRITICAL: Alem AI is waiting for OPENAI_API_KEY.")

try:
    ai = AlemAIAssistant(api_key=openai_api_key)
except Exception as e:
    print(f"Failed to initialize Alem AI: {e}")
    ai = None

def generate_ref_code():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

def check_achievements(user):
    unlocked = []
    # Условие: Первый шаг
    a1 = Achievement.query.filter_by(name="Первый шаг").first()
    if a1 and a1 not in user.achievements and user.portfolio > 0:
        user.achievements.append(a1)
        unlocked.append(a1.name)
    # Условие: Копилка
    a2 = Achievement.query.filter_by(name="Копилка").first()
    if a2 and a2 not in user.achievements and user.portfolio >= 1000:
        user.achievements.append(a2)
        unlocked.append(a2.name)
    if unlocked:
        db.session.commit()
        for name in unlocked:
            flash(f"🏆 Получено достижение: {name}", "success")

def generate_captcha():
    num1 = random.randint(1, 10)
    num2 = random.randint(1, 10)
    session['captcha_answer'] = num1 + num2
    return f"{num1} + {num2}"

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            session.pop('username', None)
            return redirect(url_for('login'))
        # Проверяем, существует ли пользователь в базе (защита от сброса БД)
        user = db.session.get(User, session.get('user_id'))
        if not user:
            session.clear()
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
@login_required
def index():
    user = db.session.get(User, session.get('user_id'))
    if not user.onboarding_completed:
        return redirect(url_for('onboarding'))

    finance = user.to_dict() if user else {}
    advice = ai.get_advice(finance) if ai else "Alem AI временно недоступен."
    total_assets = user.balance + user.portfolio + user.deposit
    
    # Накопительный график: имитация или реальные данные
    history_data = finance.get('history', [])
    if not history_data:
        # Демо-данные для красоты при первом запуске
        chart_labels = ["День 1", "День 3", "День 7", "День 10", "День 14"]
        chart_values = [20, 35, 38, 45, 52]
    else:
        chart_labels = ["Старт"]
        chart_values = [0]
        current_sum = 0
        for h in sorted(history_data, key=lambda x: x.get('time', '')):
            current_sum += h.get('invested', 0)
            chart_labels.append(h.get('time', ''))
            chart_values.append(round(current_sum, 2))
        chart_labels = chart_labels[-15:]
        chart_values = chart_values[-15:]

    # Создаем стабильный сид (ключ) на основе ID пользователя и даты
    day_seed = int(datetime.now().strftime("%Y%m%d")) + user.id
    rng = random.Random(day_seed)

    # Геймификация
    xp_current = int((user.portfolio % 1000) * 0.5) # Пример расчета XP
    xp_needed = 1000
    streak = rng.randint(3, 10) # Теперь число зафиксировано на весь день
    
    # Геймификация: Определение ранга на основе уровня
    if user.level <= 5:
        badge = {"name": "Новичок", "icon": "🥉"}
    elif user.level <= 15:
        badge = {"name": "Инвестор", "icon": "🥈"}
    else:
        badge = {"name": "Финансовый мастер", "icon": "🥇"}

    # Расчет процента роста (симуляция на основе последней инвестиции)
    volatility_map = {
        'conservative': (-0.3, 1.1),
        'moderate': (-1.4, 2.8),
        'aggressive': (-3.8, 5.5)
    }
    
    low, high = volatility_map.get(user.investment_mode, (-1.4, 2.8))
    growth_pct = rng.uniform(low, high)

    return render_template('index.html', 
                           data=finance, profile=user, advice=advice, 
                           badge=badge, growth_pct=growth_pct, 
                           total_assets=total_assets,
                           all_history=finance.get('history', [])[::-1],
                           chart_labels=chart_labels, chart_values=chart_values,
                           xp_current=xp_current, xp_needed=xp_needed,
                           streak=streak)

@app.route('/achievements')
@login_required
def achievements():
    user = db.session.get(User, session.get('user_id'))
    all_achievements = Achievement.query.all()
    return render_template('achievements.html', user=user, all_achievements=all_achievements)

@app.route('/guide')
@login_required
def guide():
    user = db.session.get(User, session.get('user_id'))
    return render_template('guide.html', user=user)

@app.route('/api/activity/<date_str>')
@login_required
def get_daily_activity(date_str):
    user_id = session.get('user_id')
    from sqlalchemy import func
    # Ожидаемый формат date_str: YYYY-MM-DD
    txs = Transaction.query.filter(
        Transaction.user_id == user_id,
        func.date(Transaction.timestamp) == date_str
    ).all()
    return jsonify([t.to_dict() for t in txs])

@app.route('/messages')
@login_required
def messages():
    user = db.session.get(User, session.get('user_id'))
    finance = user.to_dict()
    goals = finance.get('goals', [])
    primary_goal_name = goals[0]['name'] if goals else "цели"
    advice = ai.get_advice(finance) if ai else "Помощник офлайн."

    # Тестовые данные для уведомлений и напоминаний
    notifications = [
        {"icon": "bi-info-circle", "title": "Новый уровень!", "text": f"Вы достигли уровня {finance['level']}. Так держать!", "time": "1ч назад"},
        {"icon": "bi-shield-check", "title": "Безопасность", "text": "Ваш аккаунт защищен. Все системы в норме.", "time": "3ч назад"}
    ]
    
    reminders = [
        {"icon": "bi-calendar-event", "title": "Пополнение баланса", "text": "Не забудьте пополнить баланс после получения стипендии.", "date": "Скоро"},
        {"icon": "bi-bullseye", "title": "Цель близка", "text": f"До вашей цели '{primary_goal_name}' осталось совсем немного!", "date": "Сегодня"}
    ]

    return render_template('messages.html', 
                           advice=advice, 
                           notifications=notifications, 
                           reminders=reminders)

@app.route('/chat', methods=['GET', 'POST'])
@login_required
def chat():
    user = db.session.get(User, session.get('user_id'))
    finance = user.to_dict()
    
    if 'chat_history' not in session:
        session['chat_history'] = []
    
    if request.method == 'POST':
        user_message = request.form.get('message')
        if user_message and ai:
            bot_response = ai.get_chat_response(finance, user_message, session['chat_history'])
            history = list(session['chat_history'])
            history.append({'sender': 'user', 'text': user_message})
            history.append({'sender': 'bot', 'text': bot_response})
            session['chat_history'] = history[-20:] # Сохраняем последние 20 сообщений
            return redirect(url_for('chat'))
        elif not ai:
            flash("Чат временно недоступен (проверьте API ключ)", "warning")
            return redirect(url_for('chat'))

    return render_template('chat.html', chat_history=session['chat_history'])

@app.route('/history')
@login_required
def history():
    user = db.session.get(User, session.get('user_id'))
    # Получаем транзакции из БД с сортировкой по времени (сначала новые)
    history_items = Transaction.query.filter_by(user_id=user.id).order_by(Transaction.timestamp.desc()).all()
    return render_template('history.html', history=history_items, user=user)

@app.route('/chat/clear')
@login_required
def clear_chat():
    session.pop('chat_history', None)
    return redirect(url_for('chat'))

@app.route('/profile')
@login_required
def profile():
    user = db.session.get(User, session.get('user_id'))
    if not user.referral_code:
        user.referral_code = generate_ref_code()
        db.session.commit()
    total_assets = user.balance + user.portfolio + user.deposit
    return render_template('profile.html', user=user, finance=user.to_dict(), total_assets=total_assets)

@app.route('/wallet')
@login_required
def wallet():
    user = db.session.get(User, session.get('user_id'))
    total_assets = user.balance + user.portfolio + user.deposit
    return render_template('wallet.html', user=user, finance=user.to_dict(), total_assets=total_assets)

@app.route('/help')
@login_required
def help_page():
    user = db.session.get(User, session.get('user_id'))
    return render_template('help.html', user=user)

@app.route('/services')
@login_required
def services():
    user = db.session.get(User, session.get('user_id'))
    finance = user.to_dict()
    goals = finance.get("goals", [])
    goal = goals[0] if goals else {"name": "Мақсат", "target": 100000}
    progress = min((finance["portfolio"] / goal["target"]) * 100, 100) if goal['target'] > 0 else 0

    # Дополнительные данные для нового интерфейса Инвест
    asset_count = 12 # Имитация количества активов
    income_pct = 4.2 # Имитация доходности

    return render_template('services.html', 
                           data=finance, profile=user, progress=progress, 
                           goal=goal, asset_count=asset_count, income_pct=income_pct)

@app.route('/api/update_invest_settings', methods=['POST'])
@login_required
def update_invest_settings():
    user = db.session.get(User, session.get('user_id'))
    data = request.json
    
    if 'mode' in data:
        modes = {1: 'conservative', 2: 'moderate', 3: 'aggressive'}
        user.investment_mode = modes.get(int(data['mode']), 'moderate')
    
    if 'safe_mode' in data:
        user.safe_mode = bool(data['safe_mode'])

    if 'rounding_limit' in data:
        user.rounding_limit = int(data['rounding_limit'])
        
    db.session.commit()
    return jsonify({"status": "success", "mode": user.investment_mode})

@app.route('/api/ai_scan', methods=['POST'])
@login_required
def ai_scan():
    user = db.session.get(User, session.get('user_id'))
    finance = user.to_dict()
    
    # Имитация текста, полученного после OCR чека
    ocr_simulated_text = "Чек: Magnum, 1250 KZT, Категория: Продукты, Дата: Сегодня"
    
    if ai:
        # Просим ИИ проанализировать этот 'скан'
        insight = ai.get_chat_response(finance, f"Проанализируй этот скан: {ocr_simulated_text}")
    else:
        insight = "📊 Анализ: Чек распознан.\n💡 Совет: Продукты — база.\n⚡ Действие: Добавь в бюджет."
        
    return jsonify({"insight": insight})

@app.route('/leaderboard')
@login_required
def leaderboard():
    user = db.session.get(User, session.get('user_id'))
    # Получаем топ-50 пользователей, отсортированных по портфелю
    users = User.query.order_by(User.portfolio.desc()).limit(50).all()

    # Находим ранг текущего пользователя
    all_ranked = User.query.order_by(User.portfolio.desc()).all()
    rank = next((i + 1 for i, u in enumerate(all_ranked) if u.id == user.id), 0)
    
    # Функция определения уровня для шаблона
    def get_lvl_data(lvl):
        if lvl <= 3: return {"name": "Новичок", "icon": "🌱", "color": "text-slate-400"}
        if lvl <= 7: return {"name": "Ученик", "icon": "⭐", "color": "text-yellow-400"}
        if lvl <= 15: return {"name": "Инвестор", "icon": "🔥", "color": "text-orange-500"}
        if lvl <= 25: return {"name": "Эксперт", "icon": "💎", "color": "text-blue-400"}
        return {"name": "Легенда", "icon": "👑", "color": "text-purple-500"}

    activities = [
        {"text": "Арман достиг уровня Эксперт", "icon": "🔥"},
        {"text": "Алина накопила 100 000 ₸", "icon": "⭐"},
        {"text": "Данияр поднялся на #4", "icon": "🚀"}
    ]

    return render_template('leaderboard.html', 
                           users=users, user=user, rank=rank, 
                           lvl_info=get_lvl_data(user.level),
                           get_lvl_data=get_lvl_data,
                           activities=activities)

@app.route('/add_goal', methods=['POST'])
@login_required
def add_goal():
    user_id = session.get('user_id')
    name = request.form.get('name')
    target = float(request.form.get('target', 0))
    if name and target > 0:
        new_goal = DBGoal(user_id=user_id, name=name, target=target, icon="🎯")
        db.session.add(new_goal)
        db.session.commit()
        flash("Цель добавлена!", "success")
    return redirect(url_for('services'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        user_captcha = request.form.get('captcha')

        if not user_captcha or int(user_captcha) != session.get('captcha_answer'):
            flash("Неверная капча", "danger")
            return render_template('login.html', captcha=generate_captcha())

        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session.permanent = True # Запоминаем пользователя
            session['user_id'] = user.id
            session['username'] = user.email
            return redirect(url_for('index'))
        flash("Неверный логин или пароль", "danger")
    return render_template('login.html', captcha=generate_captcha())

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email', '').strip() # <-- Добавлена эта строка
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '')
        full_name = request.form.get('full_name', '').strip()
        university = request.form.get('university', '').strip()
        ref_from = request.form.get('ref_code')
        if len(password) < 6:
            flash("Пароль должен быть не менее 6 символов", "warning")
            return render_template('register.html')
        if User.query.filter( (User.email == email) | (User.phone == phone) ).first():
            flash("Email или номер телефона уже зарегистрированы", "danger")
        else:
            new_user = User(email=email, phone=phone, full_name=full_name, university=university)
            new_user.set_password(password)
            new_user.referral_code = generate_ref_code()
            
            # Логика реферала
            if ref_from:
                inviter = User.query.filter_by(referral_code=ref_from).first()
                if inviter:
                    inviter.referrals_count += 1
                    inviter.balance += 500 # Бонус пригласившему
                    new_user.balance += 200 # Бонус новичку
            
            db.session.add(new_user)
            db.session.commit()
            flash("Успешно! Теперь войдите.", "success")
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/history/clear')
@login_required
def clear_history():
    user = db.session.get(User, session.get('user_id'))
    Transaction.query.filter_by(user_id=user.id).delete()
    db.session.commit()
    flash("История очищена", "info")
    return redirect(url_for('history'))

@app.route('/transfer', methods=['POST'])
@login_required
def transfer():
    sender = db.session.get(User, session.get('user_id'))
    recipient_phone = request.form.get('phone', '').strip()
    try:
        amount = float(request.form.get('amount'))
        if amount <= 0: raise ValueError
        
        if recipient_phone == sender.phone:
            flash("Нельзя переводить самому себе", "warning")
            return redirect(url_for('index'))

        recipient = User.query.filter_by(phone=recipient_phone).first()
        if recipient and sender.balance >= amount:
            sender.balance -= amount
            recipient.balance += amount
            
            # Фиксация транзакций
            t_out = Transaction(user_id=sender.id, type='Перевод (исх.)', purchase_amount=amount, category='Переводы', invested_amount=0)
            t_in = Transaction(user_id=recipient.id, type='Перевод (вх.)', purchase_amount=amount, category='Переводы', invested_amount=0)
            db.session.add_all([t_out, t_in])
            db.session.commit()
            flash(f"Перевод {amount} ₸ успешно отправлен {recipient.full_name}", "success")
        else:
            flash("Получатель не найден или недостаточно средств на балансе", "danger")
    except ValueError:
        flash("Введите корректную сумму", "warning")
    return redirect(url_for('wallet'))

@app.route('/pay_service', methods=['POST'])
@login_required
def pay_service():
    user = db.session.get(User, session.get('user_id'))
    service_name = request.form.get('service_name')
    amount = float(request.form.get('amount', 0))
    if user.balance >= amount:
        user.balance -= amount
        t = Transaction(user_id=user.id, type='Платеж', purchase_amount=amount, category=service_name, invested_amount=0)
        db.session.add(t)
        db.session.commit()
        flash(f"Оплата {service_name} на сумму {amount} ₸ выполнена", "success")
    return redirect(url_for('index'))


@app.route('/purchase', methods=['POST'])
@login_required
def purchase():
    user = db.session.get(User, session.get('user_id'))
    engine = InvestEngine(user)
    try:
        amount = float(request.form.get('amount'))
        if amount <= 0:
            flash("Сумма покупки должна быть положительной", "warning")
            return redirect(url_for('index'))

        category = request.form.get('category', 'Другое')
        invested = engine.process_purchase(amount, category)
        if invested > 0:
            t = Transaction(user_id=user.id, type='Покупка', purchase_amount=amount, category=category, invested_amount=invested)
            db.session.add(t)
            check_achievements(user)
            flash(f"Успешно! Инвестировано {invested:.2f} ₸.", "success")
        else:
            flash("Ошибка: Недостаточно средств на балансе!", "danger")
    except ValueError:
        flash("Ошибка: Введите корректную сумму.", "warning")
    return redirect(request.referrer or url_for('index'))

@app.route('/withdraw', methods=['POST'])
@login_required
def withdraw():
    user = db.session.get(User, session.get('user_id'))
    try:
        amount = float(request.form.get('amount'))
        if user.balance >= amount:
            user.balance -= amount
            db.session.commit()
            flash(f"Выведено {amount} ₸.", "success")
        else:
            flash("Недостаточно средств.", "danger")
    except ValueError:
        pass
    return redirect(url_for('wallet'))

@app.route('/deposit', methods=['POST'])
@login_required
def deposit():
    user = db.session.get(User, session.get('user_id'))
    try:
        amount = float(request.form.get('amount'))
        engine = InvestEngine(user)
        user.balance += amount
        engine.check_auto_sweep()
        db.session.commit()
        flash(f"Баланс пополнен на {amount} ₸.", "info")
    except ValueError:
        flash("Некорректная сумма.", "warning")
    return redirect(url_for('wallet'))

@app.route('/portfolio/withdraw', methods=['POST'])
@login_required
def portfolio_withdraw():
    user = db.session.get(User, session.get('user_id'))
    try:
        amount = float(request.form.get('amount'))
        if amount > 0 and user.portfolio >= amount:
            user.portfolio -= amount
            user.balance += amount
            db.session.commit()
            flash(f"Снято с инвест фонда: {amount} ₸. Деньги зачислены на баланс.", "success")
        else:
            flash("Недостаточно средств или некорректная сумма.", "danger")
    except ValueError:
        flash("Ошибка: введите число.", "warning")
    return redirect(url_for('wallet'))

@app.route('/deposit/withdraw', methods=['POST'])
@login_required
def deposit_withdraw():
    user = db.session.get(User, session.get('user_id'))
    try:
        amount = float(request.form.get('amount'))
        if amount > 0 and user.deposit >= amount:
            user.deposit -= amount
            user.balance += amount
            db.session.commit()
            flash(f"Снято с депозита: {amount} ₸. Деньги зачислены на баланс.", "success")
        else:
            flash("Недостаточно средств или некорректная сумма.", "danger")
    except ValueError:
        flash("Ошибка: введите число.", "warning")
    return redirect(url_for('wallet'))

@app.route('/grow', methods=['POST'])
@login_required
def grow():
    user = db.session.get(User, session.get('user_id'))
    engine = InvestEngine(user)
    profit = engine.apply_market_growth()
    if profit >= 0:
        flash(f"Рынок вырос! Прибыль: {profit:.2f} ₸", "success")
    else:
        flash(f"Рынок упал! Убыток: {abs(profit):.2f} ₸", "warning")
    return redirect(url_for('index'))

@app.route('/change_mode', methods=['POST'])
@login_required
def change_mode():
    user = db.session.get(User, session.get('user_id'))
    mode = request.form.get('mode')
    if mode in ['conservative', 'moderate', 'aggressive']:
        user.investment_mode = mode
        db.session.commit()
        flash(f"Режим изменен: {mode}", "info")
    return redirect(url_for('services'))

@app.route('/add_card', methods=['POST'])
@login_required
def add_card():
    user = db.session.get(User, session.get('user_id'))
    card_number = request.form.get('card_number', '').replace(' ', '')
    expiry_date = request.form.get('expiry_date', '')
    card_holder = request.form.get('card_holder', '')

    if len(card_number) == 16 and len(expiry_date) == 5 and card_holder:
        # В реальном приложении здесь была бы валидация и токенизация карты
        # Для симуляции просто сохраняем последние 4 цифры и тип
        card_type = "Visa" if card_number.startswith('4') else "MasterCard"
        new_card = {"type": card_type, "last_four": card_number[-4:], "expiry": expiry_date, "holder": card_holder}
        cards = json.loads(user.linked_cards_json)
        cards.append(new_card)
        user.linked_cards_json = json.dumps(cards)
        db.session.commit()
        flash("Карта успешно привязана!", "success")
    else:
        flash("Некорректные данные карты. Проверьте номер и срок действия.", "danger")
    return redirect(url_for('wallet'))

# (Код сокращен для краткости, остальная логика остается прежней...)
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=True)