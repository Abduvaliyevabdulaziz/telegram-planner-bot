"""
Daily Morning & Night Wishes / Motivation Generator.
Provides a curated, non-repeating daily rotation of uplifting wishes
for the 09:00 Morning Briefing and 21:00 Evening Planning Prompt.
"""
from __future__ import annotations

import random
from datetime import date

from config import get_now

# 45 unique morning wishes & motivational boosts (coprime step 17 guarantees 45-day non-repeating cycle)
MORNING_WISHES: tuple[str, ...] = (
    "Rise and shine! Today is a blank page — write something you'll be proud of tonight.",
    "May your coffee be strong, your focus sharp, and every step today move you closer to your goals.",
    "New morning, new energy, new opportunities. You've got everything it takes to win today!",
    "Start today with gratitude and quiet confidence. Great things are built one focused hour at a time.",
    "Good morning! Small consistent actions today create massive results tomorrow.",
    "Breathe in possibility, breathe out yesterday's stress. Today belongs to you!",
    "May today bring you clarity in your decisions, peace in your heart, and momentum in your work.",
    "Every sunrise is a second chance to make progress. Make today count!",
    "You are stronger, smarter, and more capable than any challenge on today's list. Let's go!",
    "Wishing you a bright, productive morning filled with wins—both big and small.",
    "Focus on progress, not perfection. One completed task at a time builds unstoppable confidence.",
    "May good news, kind people, and smooth progress find you everywhere today!",
    "Today is full of hidden opportunities. Stay curious, stay kind, and keep moving forward.",
    "Good morning! Remember why you started, and let that purpose fuel your energy today.",
    "May your mind stay calm, your ideas flow effortlessly, and your efforts be richly rewarded.",
    "Don't wait for the perfect moment—take this morning and make it great.",
    "Wishing you clear priorities, steady energy, and a reason to smile before noon!",
    "Success is the sum of small efforts repeated day in and day out. Show up strong today!",
    "May today surprise you with unexpected blessings, fresh inspiration, and peaceful moments.",
    "Your discipline today is a gift to your future self. Make yourself proud!",
    "Good morning! Smile—you're alive, growing, and building a better life every single day.",
    "Let today be lighter, brighter, and more purposeful than yesterday.",
    "You don't have to do everything today—just do the right things with full heart.",
    "May every door you knock on today open with ease and opportunity.",
    "Wake up with determination, work with passion, and go to bed tonight with satisfaction!",
    "Wishing you unstoppable focus, creative breakthroughs, and genuine joy today.",
    "Believe in the work you're putting in—even when results are quiet, roots are growing deep.",
    "Good morning! Treat today as an adventure and every task as a stepping stone.",
    "May your hard work attract abundance, respect, and inner peace today.",
    "Keep your standards high, your heart light, and your eyes on the goal.",
    "A positive mind finds a way where others see a wall. You've got this!",
    "Wishing you a day where everything clicks into place smoothly and effortlessly.",
    "Today is a fresh start. Leave doubt behind and step boldly into what you're building.",
    "May your morning be peaceful, your afternoon productive, and your evening rewarding.",
    "Every expert was once a beginner who refused to quit. Keep sharpening your craft today!",
    "Send out good energy today and watch how fast it comes back to you.",
    "Good morning! Protect your peace, guard your time, and invest in what truly matters.",
    "May today bring you closer to the life you've been praying and working for.",
    "You are one focused day away from a completely different level of momentum.",
    "Wishing you courage to start, patience to continue, and strength to finish strong today!",
    "Let gratitude set the tone for your morning and excellence define your day.",
    "Great days don't happen by accident—they're built by people who show up like you do.",
    "May your smile be bright, your worries be light, and your wins be plenty today!",
    "Trust your journey. Every single day you're becoming wiser, stronger, and sharper.",
    "Good morning! Make today so meaningful that tonight you'll look back with pure pride.",
)

# 45 unique evening/night wishes & reflections (coprime step 19 guarantees 45-day non-repeating cycle)
NIGHT_WISHES: tuple[str, ...] = (
    "You made it through another day—be proud of every effort you gave, big or small.",
    "Rest well tonight. Tomorrow is a fresh canvas waiting for your best ideas.",
    "Let go of whatever didn't go perfectly today; keep the lessons, release the weight.",
    "May your night be peaceful, your mind quiet, and your sleep deeply restorative.",
    "Good evening! Every step you took today—even the tiny ones—still moved you forward.",
    "Take a deep breath. You did enough today. Now it's time to recharge for tomorrow.",
    "Wishing you a calm, cozy evening and a tomorrow full of bright breakthroughs.",
    "Gratitude turns an ordinary day into a blessing. Celebrate at least one win from today!",
    "Plan tomorrow with clarity, then close your eyes with peace. You're doing great.",
    "May tonight wash away all fatigue and fill you with fresh strength for the morning.",
    "Don't underestimate how far you've come. Future-you is already grateful for today's consistency.",
    "Good night! Leave today's worries at the door and welcome restful, peaceful dreams.",
    "Even slow progress is still progress. Be kind to yourself tonight.",
    "May tomorrow greet you with new energy, clear answers, and wonderful surprises.",
    "You survived 100% of your hardest days—and you're still growing stronger. Rest easy!",
    "Wishing you a quiet mind, a warm heart, and a refreshing night's sleep.",
    "Tonight, trade overthinking for a simple plan—and let yourself truly rest.",
    "Every evening is proof that you're still in the game, still learning, still rising.",
    "May peace fill your home tonight and confidence guide your steps tomorrow.",
    "Wrap up today with a smile. You gave what you had, and tomorrow brings a brand new start.",
    "Good evening! Remember: rest is not laziness—it's how champions recharge.",
    "Let tonight be gentle on your mind. Tomorrow you'll wake up sharper and stronger.",
    "Wishing you deep rest tonight so you can wake up tomorrow ready to shine.",
    "Look back at today with kindness, and look ahead to tomorrow with hope.",
    "May every concern on your mind tonight turn into clarity by morning.",
    "You're building something meaningful, one day at a time. Sleep peacefully tonight!",
    "Good night! May your dreams be sweet and your morning wake-up feel effortless.",
    "Release the stress of today—tomorrow has its own fresh grace and energy.",
    "Be proud of your patience, your effort, and your resilience today. Rest well!",
    "Wishing you a serene evening and a morning filled with renewed motivation.",
    "A calm night creates a powerful morning. Set your plan and let your mind unwind.",
    "No matter how busy today was, tonight you deserve comfort, peace, and quiet joy.",
    "May tomorrow bring you closer to your dreams than today ever did. Good night!",
    "Count your wins tonight, not your worries. You're doing better than you think.",
    "Rest your body, quiet your thoughts, and trust that everything is falling into place.",
    "Good evening! Tomorrow is another chance to surprise yourself with what you can achieve.",
    "May tonight's rest restore your energy, your focus, and your bright spirit.",
    "Thank yourself for showing up today. Now unplug, breathe, and sleep well.",
    "Wishing you a peaceful night wrapped in gratitude and quiet confidence.",
    "Tomorrow's success starts with tonight's calm preparation and good sleep.",
    "Let go of the day with grace. You're growing stronger every single week.",
    "May your evening be light, your heart be at ease, and your tomorrow be extraordinary.",
    "Sleep well knowing you're actively designing your life, one day at a time.",
    "Good night! Wake up tomorrow knowing you are capable, prepared, and unstoppable.",
    "End today with peace in your heart—your best days are still ahead of you!",
)

_MORNING_STEP = 17  # coprime with len(MORNING_WISHES) == 45
_NIGHT_STEP = 19    # coprime with len(NIGHT_WISHES) == 45


def get_daily_wish(period: str, target_date: date | None = None) -> str:
    """
    Return a deterministic, non-repeating daily wish for 'morning' or 'night'.
    Cycles through all 45 wishes in a shuffled order before repeating.
    """
    d = target_date or get_now().date()
    ordinal = d.toordinal()
    if period == "morning":
        idx = (ordinal * _MORNING_STEP) % len(MORNING_WISHES)
        return MORNING_WISHES[idx]
    idx = (ordinal * _NIGHT_STEP) % len(NIGHT_WISHES)
    return NIGHT_WISHES[idx]


def get_random_wish(period: str | None = None) -> str:
    """Return a random wish for on-demand /wish requests."""
    if period == "morning":
        return random.choice(MORNING_WISHES)
    if period == "night":
        return random.choice(NIGHT_WISHES)
    return random.choice(MORNING_WISHES + NIGHT_WISHES)
