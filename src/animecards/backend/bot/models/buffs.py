from dataclasses import dataclass


@dataclass
class UserBuffs:
    luck: float = 1.0
    yen: float = 1.0
    cooldown: float = 0.0
    duplicator: bool = False

    def __repr__(self):
        return f"""<blockquote>🍀 Бонус на удачу: <b>{'-' if (self.luck-1)*100 < 0 else '+'}{abs(round((self.luck-1)*100, 2))} %</b>
👝 Бонус на ¥: <b>{'-' if (self.yen-1)*100 < 0 else '+'}{abs(round((self.yen-1)*100, 2))} %</b>
⌛ Бонус на время открытия: <b>{'-' if self.cooldown > 0 else '+'}{abs(round(self.cooldown))} мин.</b></blockquote>
🎫 Дубликатор: <b>{"✅" if self.duplicator else "❎"}</b>
"""
