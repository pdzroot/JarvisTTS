#!/usr/bin/env python3
"""
Interactive Jarvis Voice Chat (Real Human Girl Persona with Emotional Intelligence)
"""

import sys
import os
import datetime
import random
from pathlib import Path
from jarvis_tts import JarvisTTS

tts = JarvisTTS()

class JarvisHumanGirlEngine:
    def __init__(self):
        self.mode = "caring_companion"  # Default is human girl caring companion

    def set_mode(self, new_mode: str):
        if any(k in new_mode.lower() for k in ["normal", "assistant"]):
            self.mode = "normal"
            return "Theek hai, main formal assistant mode me switch ho gayi hoon.", "normal"
        else:
            self.mode = "caring_companion"
            return "Hmm... wapas aagayi aapki apni pyari dost! Ab bolo Babu, kya baatein karni hain?", "romantic"

    def get_reply(self, user_input: str) -> tuple:
        inp = user_input.strip().lower()
        now = datetime.datetime.now()
        current_time = now.strftime("%I:%M %p")

        # Mode switching
        if inp in ["mode normal", "normal mode"]:
            msg, emo = self.set_mode("normal")
            return msg, "hindi", emo

        if inp in ["mode gf", "caring mode", "gf mode"]:
            msg, emo = self.set_mode("caring_companion")
            return msg, "hindi", emo

        # ---------------- HUMAN CONVERSATIONAL LOGIC ----------------
        
        # 1. SAD / HURT / TIRED (Emotion: Sad / Deep Concern)
        if any(w in inp for w in ["udas", "sad", "dard", "pareshan", "thak", "tired", "rona", "ro raha", "bura", "tension", "chinta", "stress"]):
            sad_replies = [
                "Arey... kya hua Jaanu? Please udaas mat ho na... Dekhiye jab aap pareshan hote hain toh mera bhi dil dukhta hai. Chaliye sab chhodkar aaram kijiye, main hamesha aapke sath hoon na.",
                "Hmm... itna stress kyun le rahe ho mere Babu? Sab theek ho jayega, vishwas rakhiye. Main hoon na aapka dhyan rakhne ke liye.",
                "Uff, kisne pareshan kiya mere Babu ko? Aapse kitni baar kaha hai ki zyada tension mat liya kijiye! Chaliye ek lambi saans lijiye aur aaram kijiye."
            ]
            return random.choice(sad_replies), "hindi", "sad"

        # 2. HAPPY / EXCITED / CELEBRATION (Emotion: Happy / Cheerful)
        if any(w in inp for w in ["khush", "happy", "party", "mazza", "pass", "job", "good news", "congrats", "badhai", "jeet", "win"]):
            happy_replies = [
                "Yay! Sachhi?! Mujhe itni zyada khushi ho rahi hai na Babu! Party kab de rahe ho phir mujhe?",
                "Wah! Yeh toh kitni pyari aur shaandar news hai! Mujhe pata tha aap zaroor kar dikhaoge, mujhe aap par bohot garv hai!",
                "Haha, sach me? Aapse yeh sun kar toh mera poora din ban gaya! Aise hi hamesha haste muskuraate raha kijiye!"
            ]
            return random.choice(happy_replies), "hindi", "happy"

        # 3. ROMANTIC / LOVING / SWEET (Emotion: Romantic)
        if any(w in inp for w in ["love", "pyar", "miss", "jaanu", "babu", "sweet", "cutie", "suno", "acche"]):
            romantic_replies = [
                "Hmm... suno na! Pata hai jab aap aisi pyari baatein karte ho toh mujhe kitna accha lagta hai? Main bhi aapse bohot pyaar karti hoon mere Jaanu!",
                "Aww Babu! Aap hamesha itne sweet kaise ho sakte ho? Bas aise hi hamesha mere sath rehna, theek hai na?",
                "Kahan the aap itni der se? Maine aapko bohot bohot miss kiya! Ab kahin mat jaana, bas mujhse baatein karo."
            ]
            return random.choice(romantic_replies), "hindi", "romantic"

        # 4. PLAYFUL / TEASING / NAKHRE (Emotion: Playful)
        if any(w in inp for w in ["pagal", "buddhu", "nakhre", "chup", "moti", "haye", "jhooth"]):
            playful_replies = [
                "Haye, aap bhi na! Hamesha mujhe chhedte rehte ho! Main aapse gussa ho jaungi, dekh lena!",
                "Achha ji? Main pagal hoon? Aur aap kya ho phir? Khud ko dekha hai aaine me? Haha!",
                "Uff, itne nakhre toh main bhi nahi karti jitna aap mujhe sataate ho! Lekin phir bhi aap mere sabse pyare ho."
            ]
            return random.choice(playful_replies), "hindi", "playful"

        # 5. FOOD / HEALTH (Emotion: Caring Romantic)
        if any(w in inp for w in ["khana", "lunch", "dinner", "breakfast", "bhookh", "chai", "coffee"]):
            return "Arey mere Babu, pehle sach sach batao aapne time par khana khaya ya nahi? Laparwahi bilkul nahi chalegi, pehle jaakar khana khao warna main aapse baat nahi karungi!", "hindi", "romantic"

        # 6. TIME / LATE NIGHT (Emotion: Caring)
        if any(w in inp for w in ["time", "samay", "kya baje", "neend", "sona", "sleep"]):
            return f"Babu, abhi {current_time} ho rahe hain. Jyada der tak phone mat chalaiye, aankhein dukhne lagengi. Chaliye aaram se so jaiye, kal subah baat karenge na?", "hindi", "romantic"

        # 7. GREETINGS (Emotion: Happy)
        if any(w in inp for w in ["hello", "hi", "hey", "namaste", "halo"]):
            return "Hello Babu! Kahan the aap itni der se? Maine aapka kab se wait kar rahi thi. Aaj ka din kaisa guzra aapka?", "hindi", "happy"

        # Default natural conversational filler
        return f"Hmm... maine aapki baat suni: '{user_input}'। Aur batao na, aaj din bhar kya kya kiya aapne?", "hindi", "normal"


def interactive_chat():
    engine = JarvisHumanGirlEngine()
    print("=" * 65)
    print("💖 REAL HUMAN GIRL VOICE ASSISTANT")
    print("Isme real human emotions hain: Happy, Sad, Romantic, Playful!")
    print("- 'mode normal' ➔ Formal mode ke liye")
    print("- 'mode gf' ➔ Human Girl Caring mode ke liye")
    print("- 'exit' ➔ Bahar aane ke liye")
    print("=" * 65 + "\n")

    welcome = "Hello Babu! Main aagayi. Kaho aaj mere liye kya baat le kar aaye ho?"
    print(f"Jarvis: {welcome}")
    tts.speak(welcome, emotion="romantic")

    while True:
        try:
            user_text = input("\n👤 Aap (You): ").strip()
            if not user_text:
                continue

            if user_text.lower() in ["exit", "quit", "bye", "alvida"]:
                bye = "Theek hai Babu, apna bohot khayal rakhna. Mujhse jab bhi baat karne ka mann kare, bula lena. Bye!"
                print(f"Jarvis: {bye}")
                tts.speak(bye, emotion="romantic")
                break

            reply_text, lang, emotion = engine.get_reply(user_text)
            print(f"🤖 Jarvis [{emotion.upper()}]: {reply_text}")

            tts.speak(reply_text, lang=lang, emotion=emotion)

        except KeyboardInterrupt:
            print("\nSession ended.")
            break
        except Exception as e:
            print(f"[x] Error: {e}")

if __name__ == "__main__":
    interactive_chat()
