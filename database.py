from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import json

db = SQLAlchemy()

user_achievements = db.Table('user_achievements',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('achievement_id', db.Integer, db.ForeignKey('achievement.id'), primary_key=True)
)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), unique=True)
    password_hash = db.Column(db.String(128))
    full_name = db.Column(db.String(100))
    nickname = db.Column(db.String(50))
    university = db.Column(db.String(100))
    address = db.Column(db.String(200))
    balance = db.Column(db.Float, default=0.0)
    portfolio = db.Column(db.Float, default=0.0)
    deposit = db.Column(db.Float, default=0.0)
    level = db.Column(db.Integer, default=1)
    referral_code = db.Column(db.String(20), unique=True)
    referrals_count = db.Column(db.Integer, default=0)
    investment_mode = db.Column(db.String(20), default='moderate')
    safe_mode = db.Column(db.Boolean, default=True)
    rounding_limit = db.Column(db.Integer, default=100)
    auto_sweep_threshold = db.Column(db.Float, default=5000.0)
    linked_cards_json = db.Column(db.Text, default='[]')
    selected_goal = db.Column(db.String(50))
    onboarding_completed = db.Column(db.Boolean, default=False)

    transactions = db.relationship('Transaction', backref='user', lazy=True)
    goals = db.relationship('Goal', backref='user', lazy=True)
    achievements = db.relationship('Achievement', secondary=user_achievements, backref=db.backref('users', lazy='dynamic'))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "balance": self.balance,
            "portfolio": self.portfolio,
            "deposit": self.deposit,
            "level": self.level,
            "investment_mode": self.investment_mode,
            "safe_mode": self.safe_mode,
            "history": [t.to_dict() for t in self.transactions],
            "goals": [g.to_dict() for g in self.goals],
            "achievements": [a.to_dict() for a in self.achievements]
        }

class Achievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    description = db.Column(db.String(200))
    icon = db.Column(db.String(20))

    def to_dict(self):
        return {"name": self.name, "description": self.description, "icon": self.icon}

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    type = db.Column(db.String(50))
    purchase_amount = db.Column(db.Float)
    category = db.Column(db.String(50), default='Прочее')
    invested_amount = db.Column(db.Float)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

    def to_dict(self):
        return {
            "type": self.type,
            "category": self.category,
            "invested": self.invested_amount,
            "time": self.timestamp.strftime("%H:%M")
        }

class Goal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100))
    target = db.Column(db.Float)
    current = db.Column(db.Float, default=0.0)
    icon = db.Column(db.String(20))

    def to_dict(self):
        return {
            "name": self.name,
            "target": self.target,
            "current": self.current,
            "icon": self.icon
        }