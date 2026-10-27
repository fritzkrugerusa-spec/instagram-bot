from __future__ import annotations

from .domain import Locale


TEMPLATES = {
    Locale.EN.value: {
        "language_choice": "Thanks for contacting SanaCore. Choose a language: 1) English  2) Қазақша  3) Русский",
        "name": "Great. What is your name?",
        "niche": "What kind of store or business do you run?",
        "website": "What is your current website? If you do not have one, reply: none.",
        "main_need": "What is the main thing you need help with?",
        "complete": "Thank you. Our SanaCore team will follow up with you soon.",
        "help": "Send STORE to start a SanaCore project conversation, or STOP to opt out.",
        "stop": "You are opted out. Send STORE if you would like to start again.",
    },
    Locale.KK.value: {
        "language_choice": "SanaCore-ға хабарласқаныңызға рақмет. Тілді таңдаңыз: 1) English  2) Қазақша  3) Русский",
        "name": "Жақсы. Атыңыз кім?",
        "niche": "Дүкеніңіз немесе бизнесіңіз қай салада?",
        "website": "Қазіргі веб-сайтыңыз қандай? Егер жоқ болса, none деп жазыңыз.",
        "main_need": "Сізге ең басты қандай көмек керек?",
        "complete": "Рақмет. SanaCore командасы сізбен жақын арада байланысады.",
        "help": "SanaCore жобасын бастау үшін STORE жіберіңіз немесе бас тарту үшін STOP жазыңыз.",
        "stop": "Сіз хабарламалардан бас тарттыңыз. Қайта бастау үшін STORE жіберіңіз.",
    },
    Locale.RU.value: {
        "language_choice": "Спасибо, что написали в SanaCore. Выберите язык: 1) English  2) Қазақша  3) Русский",
        "name": "Хорошо. Как вас зовут?",
        "niche": "В какой сфере работает ваш магазин или бизнес?",
        "website": "Какой у вас текущий сайт? Если сайта нет, напишите: none.",
        "main_need": "С чем вам в первую очередь нужна помощь?",
        "complete": "Спасибо. Команда SanaCore скоро свяжется с вами.",
        "help": "Отправьте STORE, чтобы начать разговор о проекте SanaCore, или STOP для отказа.",
        "stop": "Вы отказались от сообщений. Отправьте STORE, если хотите начать снова.",
    },
}


def text(locale: str | None, key: str) -> str:
    selected = locale if locale in TEMPLATES else Locale.EN.value
    return TEMPLATES[selected][key]
