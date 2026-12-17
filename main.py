
import asyncio
import json
import os
import random
import re
import time

from highrise import BaseBot
from highrise.models import User, Position


# =====================================================
# CONFIGURATION
# =====================================================

ROOM_ID = "6b09dd478b3a7160c1dc72e6"

MOD_USERS = {
    "fantaisiebelle",
    "kezora_",
    "iegendarys",
    "lou.vrl",
    "mlkidevil",
    "lleilow",
    "jeremy_boro",
    "sultans_of_swing",
}

VIP_USERS = {
    "fantaisiebelle",
    "kezora_",
    "iegendarys",
    "lou.vrl",
    "mlkidevil",
    "lleilow",
    "jeremy_boro",
    "sultans_of_swing",
}

VIP_PRICE = 1000
VIP_DURATION = 30 * 24 * 60 * 60

DEFAULT_BAN_DURATION = 24 * 60 * 60

PUNCH_EMOTE = "emote-judochop"
FALL_EMOTE = "emote-fail1"
PUNCH_DELAY = 0.8

EMOTES_FILE = "emotes.json"
VIP_FILE = "vip-data.json"
USER_IDS_FILE = "user-ids.json"

ROOM_INFO_MIN_DELAY = 300
ROOM_INFO_MAX_DELAY = 600

ROOM_INFO_MESSAGES = [
    "🖤 Bienvenue chez Nemesis ! Une salle chill et conviviale.",
    "✨ Chez Nemesis : respect, bonne ambiance et zéro drama !",
    "💃 Profitez de la piste de danse et amusez-vous !",
    "🌙 Restez chill et passez un agréable moment chez Nemesis.",
    "🎶 Dansez, discutez et profitez de l'ambiance Nemesis !",
]


# =====================================================
# BOT NEMESIS
# =====================================================

class Bot(BaseBot):

    TELEPORTS = {
        "vip": Position(
            x=17.0, y=20.0, z=17.0,
            facing="FrontRight"
        ),
        "f1": Position(
            x=16.0, y=8.0, z=16.0,
            facing="FrontRight"
        ),
        "bar": Position(
            x=11.0, y=0.0, z=18.0,
            facing="FrontRight"
        ),
        "piste": Position(
            x=9.0, y=0.0, z=10.0,
            facing="FrontRight"
        ),
        "porte": Position(
            x=20.0, y=0.0, z=8.0,
            facing="FrontRight"
        ),
    }

    DANCE_FLOOR_POINTS = [
        (12.5, 14.508944511414),
        (6.0100002288818, 14.5),
        (5.500141620636, 5.5099987983704),
        (12.489999771118, 5.5),
    ]

    def __init__(self):
        super().__init__()

        self.bot_id = None

        self.emotes = []
        self.dance_tasks = {}

        self.dance_floor_enabled = True
        self.dance_floor_users = set()
        self.dance_floor_paused_users = set()
        self.dance_floor_sequence = []
        self.dance_floor_index = 0
        self.dance_floor_task = None

        self.frozen_users = {}
        self.vip_data = {}
        self.user_ids = {}

        self.room_info_task = None

        self.load_emotes()
        self.load_vip()
        self.load_user_ids()

    # =================================================
    # CHARGEMENT ET SAUVEGARDE DES DONNÉES
    # =================================================

    def load_emotes(self):
        try:
            with open(EMOTES_FILE, "r", encoding="utf-8") as file:
                self.emotes = json.load(file)

            print(f"{len(self.emotes)} emotes chargées.")

        except Exception as error:
            print(f"Erreur chargement emotes : {error}")
            self.emotes = []

    def load_vip(self):
        try:
            if os.path.exists(VIP_FILE):
                with open(VIP_FILE, "r", encoding="utf-8") as file:
                    self.vip_data = json.load(file)

        except Exception as error:
            print(f"Erreur chargement VIP : {error}")
            self.vip_data = {}

    def save_vip(self):
        try:
            with open(VIP_FILE, "w", encoding="utf-8") as file:
                json.dump(
                    self.vip_data,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

        except Exception as error:
            print(f"Erreur sauvegarde VIP : {error}")

    def load_user_ids(self):
        try:
            if os.path.exists(USER_IDS_FILE):
                with open(USER_IDS_FILE, "r", encoding="utf-8") as file:
                    self.user_ids = json.load(file)

        except Exception as error:
            print(f"Erreur chargement identifiants : {error}")
            self.user_ids = {}

    def save_user_ids(self):
        try:
            with open(USER_IDS_FILE, "w", encoding="utf-8") as file:
                json.dump(
                    self.user_ids,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

        except Exception as error:
            print(f"Erreur sauvegarde identifiants : {error}")

    def remember_user(self, user):
        try:
            username = user.username.strip().lower()
            self.user_ids[username] = user.id
            self.save_user_ids()

        except Exception as error:
            print(f"Erreur mémorisation joueur : {error}")

    # =================================================
    # OUTILS ET VÉRIFICATIONS
    # =================================================

    def is_admin(self, username):
        return username.strip().lower() in MOD_USERS

    def is_vip(self, username):
        username = username.strip().lower()

        if username in VIP_USERS:
            return True

        expiration = self.vip_data.get(username)

        return bool(
            expiration and expiration > time.time()
        )

    def parse_ban_duration(self, value):
        if not value:
            return DEFAULT_BAN_DURATION

        match = re.fullmatch(
            r"(\d+)\s*(m|min|h|heure|heures|d|j|jour|jours)",
            value.lower().strip()
        )

        if not match:
            return None

        amount = int(match.group(1))
        unit = match.group(2)

        if amount <= 0:
            return None

        if unit in ["m", "min"]:
            return amount * 60

        if unit in ["h", "heure", "heures"]:
            return amount * 3600

        if unit in ["d", "j", "jour", "jours"]:
            return amount * 86400

        return None

    def format_ban_duration(self, duration):
        if duration % 86400 == 0:
            return f"{duration // 86400} jour(s)"

        if duration % 3600 == 0:
            return f"{duration // 3600} heure(s)"

        return f"{duration // 60} minute(s)"

    async def find_user_data(self, username):
        username = username.replace("@", "").strip().lower()

        try:
            response = await self.highrise.get_room_users()

            for entry in response.content:
                if isinstance(entry, tuple):
                    room_user = entry[0]
                    position = entry[1] if len(entry) > 1 else None
                else:
                    room_user = getattr(entry, "user", entry)
                    position = getattr(entry, "position", None)

                if not hasattr(room_user, "username"):
                    continue

                if room_user.username.strip().lower() == username:
                    self.remember_user(room_user)
                    return room_user, position

        except Exception as error:
            print(f"Erreur recherche joueur : {error}")

        return None, None

    async def find_user(self, username):
        target, _ = await self.find_user_data(username)
        return target

    # =================================================
    # ANNONCES AUTOMATIQUES
    # =================================================

    async def room_info_loop(self):
        previous_message = None

        while True:
            try:
                await asyncio.sleep(
                    random.randint(
                        ROOM_INFO_MIN_DELAY,
                        ROOM_INFO_MAX_DELAY
                    )
                )

                available = [
                    message
                    for message in ROOM_INFO_MESSAGES
                    if message != previous_message
                ]

                message = random.choice(
                    available or ROOM_INFO_MESSAGES
                )

                await self.highrise.chat(message)
                previous_message = message

                print(f"Annonce envoyée : {message}")

            except asyncio.CancelledError:
                break

            except Exception as error:
                print(f"Erreur annonce automatique : {error}")
                await asyncio.sleep(10)

    # =================================================
    # DÉMARRAGE DU BOT
    # =================================================

    async def on_start(self, session_metadata):
        self.bot_id = session_metadata.user_id

        target_position = Position(
            x=19.999799728394,
            y=0.25,
            z=9.0099983215332,
            facing="FrontRight"
        )

        for attempt in range(1, 4):
            try:
                await asyncio.sleep(
                    1.5 if attempt == 1 else 1.0
                )

                result = await self.highrise.teleport(
                    self.bot_id,
                    target_position
                )

                print(
                    f"Téléportation tentative {attempt}/3 : {result}"
                )

                await asyncio.sleep(0.75)

                room_users = await self.highrise.get_room_users()
                bot_position = None

                for room_user, position in room_users.content:
                    if room_user.id == self.bot_id:
                        bot_position = position
                        break

                if bot_position is not None:
                    print(f"Position du bot : {bot_position}")

                    if (
                        isinstance(bot_position, Position)
                        and abs(bot_position.x - target_position.x) < 0.05
                        and abs(bot_position.y - target_position.y) < 0.05
                        and abs(bot_position.z - target_position.z) < 0.05
                    ):
                        print("Nemesis est bien positionné.")
                        break

            except Exception as error:
                print(
                    f"Erreur placement tentative {attempt}/3 : {error}"
                )

        if (
            self.room_info_task is None
            or self.room_info_task.done()
        ):
            self.room_info_task = asyncio.create_task(
                self.room_info_loop()
            )

        print(
            "Annonces automatiques Nemesis activées "
            "(intervalle aléatoire de 5 à 10 minutes)."
        )

    # =================================================
    # TÉLÉPORTATIONS
    # =================================================

    async def teleport_user(self, user, destination):
        if (
            destination.lower() == "vip"
            and not self.is_vip(user.username)
        ):
            await self.highrise.send_whisper(
                user.id,
                "🔒 Accès VIP réservé aux membres VIP ! 🖤\n"
                "Le VIP coûte 1000 Gold pour 30 jours.\n"
                "Envoie un tip de 1000 Gold a fantaisiebelle pour obtenir ton VIP."
            )
            return

        try:
            await self.highrise.teleport(
                user.id,
                self.TELEPORTS[destination]
            )

        except Exception as error:
            print(f"Erreur téléportation : {error}")

            await self.highrise.send_whisper(
                user.id,
                "Impossible de te téléporter."
            )

    # =================================================
    # FREEZE ET UNFREEZE
    # =================================================

    async def freeze_user(self, admin, target):
        if target.id in self.frozen_users:
            await self.highrise.send_whisper(
                admin.id,
                f"{target.username} est déjà freeze."
            )
            return

        _, position = await self.find_user_data(target.username)

        if position is None:
            await self.highrise.send_whisper(
                admin.id,
                "Impossible de récupérer la position du joueur."
            )
            return

        self.frozen_users[target.id] = position

        await self.highrise.send_whisper(
            admin.id,
            f"{target.username} est maintenant freeze !"
        )

        await self.highrise.send_whisper(
            target.id,
            "Tu as été freeze par un admin."
        )

    async def unfreeze_user(self, admin, target):
        if target.id not in self.frozen_users:
            await self.highrise.send_whisper(
                admin.id,
                f"{target.username} n'est pas freeze."
            )
            return

        self.frozen_users.pop(target.id, None)

        await self.highrise.send_whisper(
            admin.id,
            f"{target.username} est maintenant libre."
        )

        await self.highrise.send_whisper(
            target.id,
            "Tu as été unfreeze. Tu peux bouger !"
        )

    # =================================================
    # PISTE DE DANSE AUTOMATIQUE
    # =================================================

    def is_on_dance_floor(self, position):
        if not hasattr(position, "x") or not hasattr(position, "z"):
            return False

        x = position.x
        z = position.z
        points = self.DANCE_FLOOR_POINTS

        inside = False
        j = len(points) - 1

        for i in range(len(points)):
            xi, zi = points[i]
            xj, zj = points[j]

            if (zi > z) != (zj > z):
                intersection = (
                    (xj - xi) * (z - zi) / (zj - zi) + xi
                )

                if x < intersection:
                    inside = not inside

            j = i

        return inside

    def get_animated_dances(self):
        dances = []

        for emote in self.emotes:
            emote_id = str(emote.get("id", "")).lower()
            duration = float(emote.get("duration", 0) or 0)

            is_dance = (
                emote_id.startswith("dance-")
                or emote_id.startswith("idle-dance-")
            )

            if is_dance and duration >= 3:
                dances.append(emote)

        return dances

    async def dance_floor_loop(self):
        current_task = asyncio.current_task()

        try:
            while (
                self.dance_floor_enabled
                and self.dance_floor_users
            ):
                if not self.dance_floor_sequence:
                    break

                emote = self.dance_floor_sequence[
                    self.dance_floor_index
                ]

                duration = max(
                    0.1,
                    float(emote.get("duration", 3))
                )

                users = list(self.dance_floor_users)

                await asyncio.gather(
                    *[
                        self.highrise.send_emote(
                            emote["id"],
                            dancer_id
                        )
                        for dancer_id in users
                    ],
                    return_exceptions=True
                )

                await asyncio.sleep(duration)

                self.dance_floor_index = (
                    self.dance_floor_index + 1
                ) % len(self.dance_floor_sequence)

        except asyncio.CancelledError:
            pass

        except Exception as error:
            print(f"Erreur boucle piste de danse : {error}")

        finally:
            if self.dance_floor_task is current_task:
                self.dance_floor_task = None

    async def dance_floor_start(self, user_id):
        dance_emotes = self.get_animated_dances()

        if not dance_emotes:
            print("Aucune danse animée valide dans emotes.json.")
            return

        if user_id in self.dance_floor_users:
            return

        self.dance_floor_users.add(user_id)

        if (
            self.dance_floor_task is None
            or self.dance_floor_task.done()
        ):
            sequence_length = min(5, len(dance_emotes))

            self.dance_floor_sequence = random.sample(
                dance_emotes,
                sequence_length
            )

            self.dance_floor_index = 0

            self.dance_floor_task = asyncio.create_task(
                self.dance_floor_loop()
            )

        else:
            emote = self.dance_floor_sequence[
                self.dance_floor_index
            ]

            try:
                await self.highrise.send_emote(
                    emote["id"],
                    user_id
                )

            except Exception as error:
                print(
                    f"Erreur démarrage danse piste pour {user_id} : {error}"
                )

        print(f"{user_id} a rejoint la danse collective.")

    async def dance_floor_stop(self, user_id):
        self.dance_floor_users.discard(user_id)

        await self.stop_emote(user_id)

        print(f"Danse automatique arrêtée pour {user_id}.")

        if not self.dance_floor_users:
            task = self.dance_floor_task
            self.dance_floor_task = None

            if task and not task.done():
                task.cancel()

            self.dance_floor_sequence = []
            self.dance_floor_index = 0

    # =================================================
    # DÉPLACEMENT ET GESTION DU FREEZE
    # =================================================

    async def on_user_move(self, user_id, position: Position):
        if hasattr(user_id, "id"):
            user_id = user_id.id

        if self.dance_floor_enabled:
            on_floor = self.is_on_dance_floor(position)

            if not on_floor:
                self.dance_floor_paused_users.discard(user_id)

                if user_id in self.dance_floor_users:
                    await self.dance_floor_stop(user_id)

            elif (
                on_floor
                and user_id not in self.dance_floor_users
                and user_id not in self.dance_floor_paused_users
            ):
                await self.dance_floor_start(user_id)

        elif user_id in self.dance_floor_users:
            await self.dance_floor_stop(user_id)

        if user_id not in self.frozen_users:
            return

        frozen_position = self.frozen_users[user_id]

        try:
            same_position = (
                abs(position.x - frozen_position.x) < 0.01
                and abs(position.y - frozen_position.y) < 0.01
                and abs(position.z - frozen_position.z) < 0.01
            )

            if same_position:
                return

            await self.highrise.teleport(
                user_id,
                frozen_position
            )

        except Exception as error:
            print(f"Erreur freeze : {error}")

    # =================================================
    # BAN ET UNBAN
    # =================================================

    async def ban_user(self, admin, target, duration):
        if target.id == admin.id:
            await self.highrise.send_whisper(
                admin.id,
                "Tu ne peux pas te bannir toi-même."
            )
            return

        if self.is_admin(target.username):
            await self.highrise.send_whisper(
                admin.id,
                "Tu ne peux pas bannir un autre admin."
            )
            return

        try:
            await self.highrise.moderate_room(
                target.id,
                "ban",
                duration
            )

            await self.stop_emote(
                target.id,
                replace_animation=False
            )

            self.frozen_users.pop(target.id, None)
            self.dance_floor_users.discard(target.id)

            duration_text = self.format_ban_duration(duration)

            await self.highrise.send_whisper(
                admin.id,
                f"{target.username} a été banni pendant {duration_text}."
            )

            print(
                f"{target.username} banni pendant {duration_text} "
                f"par {admin.username}"
            )

        except Exception as error:
            print(f"Erreur ban : {error}")

            await self.highrise.send_whisper(
                admin.id,
                "Le bannissement a échoué. Vérifie les permissions du bot."
            )

    async def unban_user(self, admin, username):
        username = username.replace("@", "").strip().lower()

        if username in MOD_USERS:
            await self.highrise.send_whisper(
                admin.id,
                "Cette commande ne peut pas être utilisée sur un admin."
            )
            return

        target_id = self.user_ids.get(username)

        if not target_id:
            await self.highrise.send_whisper(
                admin.id,
                f"Identifiant inconnu pour @{username}. "
                "Le bot doit avoir rencontré ce joueur au moins une fois "
                "pour enregistrer son identifiant."
            )
            return

        try:
            await self.highrise.moderate_room(
                target_id,
                "unban",
                0
            )

            await self.highrise.send_whisper(
                admin.id,
                f"Le bannissement de @{username} a été retiré."
            )

            print(f"{username} débanni par {admin.username}")

        except Exception as error:
            print(f"Erreur unban : {error}")

            await self.highrise.send_whisper(
                admin.id,
                "Le débannissement a échoué. "
                "Vérifie les permissions du bot et l'identifiant du joueur."
            )

    # =================================================
    # KICK
    # =================================================

    async def kick_user(self, admin, target):
        if target.id == admin.id:
            await self.highrise.send_whisper(
                admin.id,
                "Tu ne peux pas t'expulser toi-même."
            )
            return

        if self.is_admin(target.username):
            await self.highrise.send_whisper(
                admin.id,
                "Tu ne peux pas expulser un autre admin."
            )
            return

        try:
            await self.highrise.moderate_room(
                target.id,
                "kick",
                0
            )

            await self.stop_emote(
                target.id,
                replace_animation=False
            )

            self.frozen_users.pop(target.id, None)
            self.dance_floor_users.discard(target.id)

            await self.highrise.send_whisper(
                admin.id,
                f"{target.username} a été expulsé de la salle."
            )

            print(f"{target.username} expulsé par {admin.username}")

        except Exception as error:
            print(f"Erreur kick : {error}")

            await self.highrise.send_whisper(
                admin.id,
                "L'expulsion a échoué. Vérifie les permissions du bot."
            )

    # =================================================
    # MUTE ET UNMUTE
    # =================================================

    async def mute_user(self, admin, target):
        if target.id == admin.id:
            await self.highrise.send_whisper(
                admin.id,
                "Tu ne peux pas te mute toi-même."
            )
            return

        if self.is_admin(target.username):
            await self.highrise.send_whisper(
                admin.id,
                "Tu ne peux pas mute un autre admin."
            )
            return

        try:
            await self.highrise.moderate_room(
                target.id,
                "mute",
                0
            )

            await self.highrise.send_whisper(
                admin.id,
                f"{target.username} a été mute."
            )

        except Exception as error:
            print(f"Erreur mute : {error}")

            await self.highrise.send_whisper(
                admin.id,
                "Impossible de mute ce membre."
            )

    async def unmute_user(self, admin, target):
        try:
            await self.highrise.moderate_room(
                target.id,
                "unmute",
                0
            )

            await self.highrise.send_whisper(
                admin.id,
                f"{target.username} a été unmute."
            )

        except Exception as error:
            print(f"Erreur unmute : {error}")

            await self.highrise.send_whisper(
                admin.id,
                "Impossible de unmute ce membre."
            )

    # =================================================
    # SYSTÈME DE DANSE
    # =================================================

    async def dance_loop(self, user_id, emote):
        current_task = asyncio.current_task()

        try:
            while True:
                await self.highrise.send_emote(
                    emote["id"],
                    user_id
                )

                duration = float(emote.get("duration", 3))
                await asyncio.sleep(max(0.1, duration))

        except asyncio.CancelledError:
            pass

        except Exception as error:
            print(f"Erreur danse : {error}")

        finally:
            if self.dance_tasks.get(user_id) is current_task:
                self.dance_tasks.pop(user_id, None)

    async def play_emote(self, user_id, emote):
        await self.stop_emote(
            user_id,
            replace_animation=False
        )

        task = asyncio.create_task(
            self.dance_loop(user_id, emote)
        )

        self.dance_tasks[user_id] = task

    async def stop_emote(
        self,
        user_id,
        replace_animation=True
    ):
        task = self.dance_tasks.get(user_id)

        if task:
            task.cancel()

            try:
                await task
            except asyncio.CancelledError:
                pass

        if replace_animation:
            try:
                await self.highrise.send_emote(
                    "emote-tired",
                    user_id
                )

            except Exception as error:
                print(f"Erreur arrêt emote : {error}")

    # =================================================
    # DANSE PAR NUMÉRO OU PAR NOM
    # =================================================

    async def dance_by_number(self, user, number):
        try:
            index = int(number) - 1

            if index < 0 or index >= len(self.emotes):
                await self.highrise.send_whisper(
                    user.id,
                    "Numéro d'emote invalide."
                )
                return True

            emote = self.emotes[index]

            await self.play_emote(user.id, emote)

            await self.highrise.send_whisper(
                user.id,
                f"Danse lancée : {emote['name']}."
            )

            return True

        except Exception as error:
            print(f"Erreur danse numéro : {error}")
            return False

    async def dance_by_name(self, user, name):
        search = name.strip().lower()

        matching_emote = next(
            (
                emote for emote in self.emotes
                if emote["name"].strip().lower() == search
            ),
            None
        )

        if not matching_emote:
            return False

        await self.play_emote(
            user.id,
            matching_emote
        )

        await self.highrise.send_whisper(
            user.id,
            f"Danse lancée : {matching_emote['name']}."
        )

        return True

    # =================================================
    # PUNCH
    # =================================================

    async def punch_user(self, user, target):
        try:
            await self.stop_emote(
                user.id,
                replace_animation=False
            )

            await self.stop_emote(
                target.id,
                replace_animation=False
            )

            await self.highrise.send_emote(
                PUNCH_EMOTE,
                user.id
            )

            await asyncio.sleep(PUNCH_DELAY)

            await self.highrise.send_emote(
                FALL_EMOTE,
                target.id
            )

            await self.highrise.send_whisper(
                user.id,
                f"Tu as poussé {target.username} !"
            )

        except Exception as error:
            print(f"Erreur punch : {error}")

            await self.highrise.send_whisper(
                user.id,
                "Impossible de réaliser le punch."
            )

    # =================================================
    # VIP
    # =================================================

    async def add_vip(self, username):
        username = username.strip().lower()

        self.vip_data[username] = (
            time.time() + VIP_DURATION
        )

        self.save_vip()

    async def on_tip(self, sender: User, receiver: User, tip):
        try:
            if receiver.id != self.bot_id:
                return

            if tip.amount < VIP_PRICE:
                return

            await self.add_vip(sender.username)

            await self.highrise.send_whisper(
                sender.id,
                "🖤 Félicitations ! Ton VIP Nemesis est activé "
                "pour 30 jours grâce à ton tip de 1000 Gold !"
            )

        except Exception as error:
            print(f"Erreur VIP : {error}")

    # =================================================
    # ARRIVÉE DES JOUEURS
    # =================================================

    async def on_user_join(
        self,
        user: User,
        position: Position
    ):
        try:
            self.remember_user(user)

            username = user.username.strip().lower()

            welcome_messages = {
                "mlkidevil":
                    "😂 @Mlkidevil : la noob de fortnite est arrivée",

                "kezora_":
                    "🦖 @kezora_ : Le Dino arrive faites RWARRrr !",

                "fantaisiebelle":
                    "🐥 @fantaisiebelle : Le petit poussin fait Quick Quick !",

                "iegendarys":
                    "👑 @Iegendarys : La légende des refs est là, attention !",

                "lou.vrl":
                    "🔥 @lou.vrl : La folle de Nemesis dans la place, rien ne l'arrête",
                
                "sultans_of_swing":
                    "😈 @sultans_of_swing: Le bourreau de N ",
            
                "lleilow":
                    "💅 @lLeilow: La barbie de Nemesis vient d'arrivée ",
            }

            message = welcome_messages.get(
                username,
                f"Bonjour @{user.username} ! "
                "Bienvenue chez Nemesis ! 🖤"
            )

            await self.highrise.chat(message)

        except Exception as error:
            print(f"Erreur bienvenue : {error}")

    # =================================================
    # COMMANDES CHAT
    # =================================================

    async def on_chat(self, user: User, message: str):
        self.remember_user(user)

        command = message.strip()
        lower_command = command.lower()

        # ---------------------------------------------
        # TIPS : LEADER UNIQUEMENT
        # ---------------------------------------------

        tip_match = re.fullmatch(
            r"!tip\s+(all|@[^\s]+)\s+(\d+)",
            command,
            re.IGNORECASE
        )

        if lower_command.startswith("!tip"):
            if user.username.strip().lower() != "fantaisiebelle":
                await self.highrise.send_whisper(
                    user.id,
                    "Cette commande est réservée à la leader @fantaisiebelle."
                )
                return

            if not tip_match:
                await self.highrise.send_whisper(
                    user.id,
                    "Utilisation : !tip @pseudo 100 ou !tip all 100. "
                    "Montants : 1, 5, 10, 50, 100, 500, 1000, "
                    "5000 ou 10000 Gold."
                )
                return

            destination = tip_match.group(1).lower()
            amount = int(tip_match.group(2))

            gold_bars = {
                1: "gold_bar_1",
                5: "gold_bar_5",
                10: "gold_bar_10",
                50: "gold_bar_50",
                100: "gold_bar_100",
                500: "gold_bar_500",
                1000: "gold_bar_1k",
                5000: "gold_bar_5000",
                10000: "gold_bar_10k",
            }

            if amount not in gold_bars:
                await self.highrise.send_whisper(
                    user.id,
                    "Montant non disponible. Choisis : 1, 5, 10, 50, "
                    "100, 500, 1000, 5000 ou 10000 Gold."
                )
                return

            if destination == "all":
                try:
                    response = await self.highrise.get_room_users()

                    recipients = []
                    seen_ids = set()

                    for entry in response.content:
                        room_user = (
                            entry[0]
                            if isinstance(entry, tuple)
                            else getattr(entry, "user", entry)
                        )

                        if not hasattr(room_user, "id"):
                            continue

                        if room_user.id == self.bot_id:
                            continue

                        if room_user.id in seen_ids:
                            continue

                        recipients.append(room_user)
                        seen_ids.add(room_user.id)

                    if not recipients:
                        await self.highrise.send_whisper(
                            user.id,
                            "Aucun membre à tip dans la salle."
                        )
                        return

                    sent = 0
                    failed = []

                    for recipient in recipients:
                        try:
                            await self.highrise.tip_user(
                                recipient.id,
                                gold_bars[amount]
                            )

                            sent += 1
                            await asyncio.sleep(0.25)

                        except Exception as error:
                            failed.append(recipient.username)
                            print(
                                f"Échec tip vers {recipient.username} : {error}"
                            )

                    await self.highrise.send_whisper(
                        user.id,
                        f"Tips terminés : {sent}/{len(recipients)} "
                        f"membres ont reçu {amount} Gold."
                        + (
                            f" Échecs : {', '.join(failed[:10])}."
                            if failed else ""
                        )
                    )

                except Exception as error:
                    print(f"Erreur commande !tip all : {error}")

                    await self.highrise.send_whisper(
                        user.id,
                        "Impossible d'envoyer les tips. "
                        "Vérifie le solde Gold du bot."
                    )

                return

            target_name = destination[1:]
            target = await self.find_user(target_name)

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    f"Joueur introuvable dans la salle : @{target_name}"
                )
                return

            try:
                await self.highrise.tip_user(
                    target.id,
                    gold_bars[amount]
                )

                await self.highrise.send_whisper(
                    user.id,
                    f"{amount} Gold envoyé(s) à @{target.username}."
                )

            except Exception as error:
                print(f"Erreur tip vers {target.username} : {error}")

                await self.highrise.send_whisper(
                    user.id,
                    "Le tip a échoué. Vérifie le solde Gold du bot."
                )

            return

        # ---------------------------------------------
        # ACTIVATION / DÉSACTIVATION PISTE
        # ---------------------------------------------

        if lower_command in ["!piste on", "!piste off"]:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            if lower_command == "!piste on":
                self.dance_floor_enabled = True

                await self.highrise.send_whisper(
                    user.id,
                    "La piste de danse est activée !"
                )

            else:
                self.dance_floor_enabled = False

                for dancer_id in list(self.dance_floor_users):
                    await self.dance_floor_stop(dancer_id)

                if (
                    self.dance_floor_task
                    and not self.dance_floor_task.done()
                ):
                    self.dance_floor_task.cancel()

                self.dance_floor_task = None
                self.dance_floor_sequence = []
                self.dance_floor_index = 0

                await self.highrise.send_whisper(
                    user.id,
                    "La piste de danse est désactivée."
                )

            return

        # ---------------------------------------------
        # POSITION
        # ---------------------------------------------

        if lower_command == "!position":
            _, position = await self.find_user_data(user.username)

            if position:
                await self.highrise.send_whisper(
                    user.id,
                    f"Tes coordonnées : X={position.x}, "
                    f"Y={position.y}, Z={position.z}, "
                    f"Facing={position.facing}"
                )
            else:
                await self.highrise.send_whisper(
                    user.id,
                    "Impossible de récupérer ta position."
                )

            return

        # ---------------------------------------------
        # ARRÊTER SA DANSE
        # ---------------------------------------------

        if lower_command in ["arrêt", "arret", "stop", "!stop"]:
            self.dance_floor_paused_users.add(user.id)

            if user.id in self.dance_floor_users:
                await self.dance_floor_stop(user.id)
            else:
                await self.stop_emote(user.id)

            await self.highrise.send_whisper(
                user.id,
                "Ta danse a été arrêtée."
            )

            return

        # ---------------------------------------------
        # ARRÊTER LA DANSE D'UN AUTRE JOUEUR
        # ---------------------------------------------

        stop_match = re.match(
            r"^(?:arrêt|arret|stop)\s+@(.+)$",
            command,
            re.IGNORECASE
        )

        if stop_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            target_name = stop_match.group(1).strip()
            target = await self.find_user(target_name)

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    f"Joueur introuvable : {target_name}"
                )
                return

            self.dance_floor_paused_users.add(target.id)

            if target.id in self.dance_floor_users:
                await self.dance_floor_stop(target.id)
            else:
                await self.stop_emote(target.id)

            await self.highrise.send_whisper(
                user.id,
                f"Danse de {target.username} arrêtée."
            )

            return

        # ---------------------------------------------
        # KICK
        # ---------------------------------------------

        kick_match = re.match(
            r"^!kick\s+@(.+)$",
            command,
            re.IGNORECASE
        )

        if kick_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            target = await self.find_user(
                kick_match.group(1).strip()
            )

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    "Joueur introuvable."
                )
                return

            await self.kick_user(user, target)
            return

        # ---------------------------------------------
        # BAN
        # ---------------------------------------------

        ban_match = re.match(
            r"^!ban\s+@(.+?)(?:\s+(\d+\s*(?:m|min|h|heure|heures|d|j|jour|jours)))?$",
            command,
            re.IGNORECASE
        )

        if ban_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            target_name = ban_match.group(1).strip()
            duration_input = ban_match.group(2)

            duration = self.parse_ban_duration(duration_input)

            if duration is None:
                await self.highrise.send_whisper(
                    user.id,
                    "Durée invalide. Exemples : 30m, 2h, 1d, 7d."
                )
                return

            target = await self.find_user(target_name)

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    "Joueur introuvable."
                )
                return

            await self.ban_user(user, target, duration)
            return

        # ---------------------------------------------
        # UNBAN
        # ---------------------------------------------

        unban_match = re.match(
            r"^!unban\s+@(.+)$",
            command,
            re.IGNORECASE
        )

        if unban_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            await self.unban_user(
                user,
                unban_match.group(1).strip()
            )
            return

        # ---------------------------------------------
        # MUTE
        # ---------------------------------------------

        mute_match = re.match(
            r"^!mute\s+@(.+)$",
            command,
            re.IGNORECASE
        )

        if mute_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            target = await self.find_user(
                mute_match.group(1).strip()
            )

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    "Joueur introuvable."
                )
                return

            await self.mute_user(user, target)
            return

        # ---------------------------------------------
        # UNMUTE
        # ---------------------------------------------

        unmute_match = re.match(
            r"^!unmute\s+@(.+)$",
            command,
            re.IGNORECASE
        )

        if unmute_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            target = await self.find_user(
                unmute_match.group(1).strip()
            )

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    "Joueur introuvable."
                )
                return

            await self.unmute_user(user, target)
            return

        # ---------------------------------------------
        # FREEZE
        # ---------------------------------------------

        freeze_match = re.match(
            r"^!freeze\s+@(.+)$",
            command,
            re.IGNORECASE
        )

        if freeze_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            target = await self.find_user(
                freeze_match.group(1).strip()
            )

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    "Joueur introuvable."
                )
                return

            await self.freeze_user(user, target)
            return

        # ---------------------------------------------
        # UNFREEZE
        # ---------------------------------------------

        unfreeze_match = re.match(
            r"^!unfreeze\s+@(.+)$",
            command,
            re.IGNORECASE
        )

        if unfreeze_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            target = await self.find_user(
                unfreeze_match.group(1).strip()
            )

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    "Joueur introuvable."
                )
                return

            await self.unfreeze_user(user, target)
            return

        # ---------------------------------------------
        # PUNCH
        # ---------------------------------------------

        punch_match = re.match(
            r"^!punch\s+@(.+)$",
            command,
            re.IGNORECASE
        )

        if punch_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            target = await self.find_user(
                punch_match.group(1).strip()
            )

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    "Joueur introuvable."
                )
                return

            await self.punch_user(user, target)
            return

        # ---------------------------------------------
        # SUMMON : TELEPORTER UN MEMBRE VERS L'ADMIN
        # Exemple : !summom @pseudo:
        # ---------------------------------------------

        summon_match = re.fullmatch(
            r"!summom\s+@?([^\s:]+):?",
            command,
            re.IGNORECASE
        )

        if summon_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            target_name = summon_match.group(1).strip()
            target = await self.find_user(target_name)

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    f"Joueur introuvable dans la salle : @{target_name}"
                )
                return

            _, admin_position = await self.find_user_data(user.username)

            if admin_position is None:
                await self.highrise.send_whisper(
                    user.id,
                    "Impossible de récupérer ta position."
                )
                return

            try:
                await self.highrise.teleport(
                    target.id,
                    admin_position
                )

                await self.highrise.send_whisper(
                    user.id,
                    f"{target.username} a été téléporté vers toi !"
                )

                await self.highrise.send_whisper(
                    target.id,
                    f"Tu as été téléporté vers {user.username}."
                )

            except Exception as error:
                print(f"Erreur summon : {error}")

                await self.highrise.send_whisper(
                    user.id,
                    "Impossible de téléporter ce membre."
                )

            return

        # ---------------------------------------------
        # TÉLÉPORTER UN MEMBRE (ADMIN)
        # ---------------------------------------------

        tp_match = re.match(
            r"^(vip|f1|bar|piste|dance|porte|door)\s+@(.+)$",
            command,
            re.IGNORECASE
        )

        if tp_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            destination = tp_match.group(1).lower()

            if destination == "dance":
                destination = "piste"
            elif destination == "door":
                destination = "porte"

            target_name = tp_match.group(2).strip()
            target = await self.find_user(target_name)

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    f"Joueur introuvable : {target_name}"
                )
                return

            if (
                destination == "vip"
                and not self.is_vip(target.username)
            ):
                await self.highrise.send_whisper(
                    user.id,
                    f"{target.username} ne possède pas le VIP."
                )
                return

            try:
                await self.highrise.teleport(
                    target.id,
                    self.TELEPORTS[destination]
                )

                await self.highrise.send_whisper(
                    user.id,
                    f"{target.username} a été téléporté vers "
                    f"{destination.upper()}."
                )

                await self.highrise.send_whisper(
                    target.id,
                    f"Un admin t'a téléporté vers "
                    f"{destination.upper()}."
                )

            except Exception as error:
                print(f"Erreur téléportation : {error}")

                await self.highrise.send_whisper(
                    user.id,
                    "Impossible de téléporter ce membre."
                )

            return

        # ---------------------------------------------
        # DANSE SUR TOUS LES MEMBRES (ADMIN)
        # Exemple : 12 all
        # ---------------------------------------------

        admin_dance_all_match = re.fullmatch(
            r"(\d+)\s+all",
            command,
            re.IGNORECASE
        )

        if admin_dance_all_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            try:
                number = int(admin_dance_all_match.group(1))
                index = number - 1

                if index < 0 or index >= len(self.emotes):
                    await self.highrise.send_whisper(
                        user.id,
                        "Numéro d'emote invalide."
                    )
                    return

                emote = self.emotes[index]

                response = await self.highrise.get_room_users()

                recipients = []
                seen_ids = set()

                for entry in response.content:
                    room_user = (
                        entry[0]
                        if isinstance(entry, tuple)
                        else getattr(entry, "user", entry)
                    )

                    if not hasattr(room_user, "id"):
                        continue

                    if room_user.id == self.bot_id:
                        continue

                    if room_user.id in seen_ids:
                        continue

                    recipients.append(room_user)
                    seen_ids.add(room_user.id)

                if not recipients:
                    await self.highrise.send_whisper(
                        user.id,
                        "Aucun membre présent dans la salle."
                    )
                    return

                sent = 0
                failed = []

                for recipient in recipients:
                    try:
                        await self.play_emote(
                            recipient.id,
                            emote
                        )

                        sent += 1
                        await asyncio.sleep(0.1)

                    except Exception as error:
                        failed.append(recipient.username)

                        print(
                            f"Erreur emote all sur "
                            f"{recipient.username} : {error}"
                        )

                await self.highrise.send_whisper(
                    user.id,
                    f"🖤 Emote « {emote['name']} » lancée "
                    f"sur {sent}/{len(recipients)} membres."
                    + (
                        f" Échecs : {', '.join(failed[:10])}."
                        if failed else ""
                    )
                )

            except Exception as error:
                print(f"Erreur commande emote all : {error}")

                await self.highrise.send_whisper(
                    user.id,
                    "Impossible de lancer l'emote sur tous les membres."
                )

            return

        # ---------------------------------------------
        # DANSE SUR UN AUTRE JOUEUR (ADMIN)
        # Exemple : 12 @pseudo
        # ---------------------------------------------

        admin_dance_match = re.match(
            r"^(\d+)\s+@(.+)$",
            command
        )

        if admin_dance_match:
            if not self.is_admin(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Commande réservée aux admins."
                )
                return

            number = admin_dance_match.group(1)
            target_name = admin_dance_match.group(2).strip()

            target = await self.find_user(target_name)

            if not target:
                await self.highrise.send_whisper(
                    user.id,
                    "Joueur introuvable."
                )
                return

            try:
                index = int(number) - 1

                if index < 0 or index >= len(self.emotes):
                    await self.highrise.send_whisper(
                        user.id,
                        "Numéro d'emote invalide."
                    )
                    return

                await self.play_emote(
                    target.id,
                    self.emotes[index]
                )

                await self.highrise.send_whisper(
                    user.id,
                    f"Danse lancée sur {target.username}."
                )

            except Exception as error:
                print(f"Erreur danse admin : {error}")

            return

        # ---------------------------------------------
        # DANSE PAR NUMÉRO
        # ---------------------------------------------

        if command.isdigit():
            await self.dance_by_number(user, command)
            return

        # ---------------------------------------------
        # EMOTE PAR NUMÉRO
        # ---------------------------------------------

        emote_match = re.match(
            r"^!emote\s+(\d+)$",
            command,
            re.IGNORECASE
        )

        if emote_match:
            await self.dance_by_number(
                user,
                emote_match.group(1)
            )
            return

        # ---------------------------------------------
        # DANSE PAR NOM
        # ---------------------------------------------

        if await self.dance_by_name(user, command):
            return

        # ---------------------------------------------
        # TÉLÉPORTATIONS PERSONNELLES
        # ---------------------------------------------

        teleport_aliases = {
            "piste": "piste",
            "dance": "piste",
            "porte": "porte",
            "door": "porte",
            "vip": "vip",
            "f1": "f1",
            "bar": "bar",
        }

        if lower_command in teleport_aliases:
            await self.teleport_user(
                user,
                teleport_aliases[lower_command]
            )
            return

        # ---------------------------------------------
        # INFORMATIONS VIP
        # ---------------------------------------------

        if lower_command == "!vip":
            if self.is_vip(user.username):
                await self.highrise.send_whisper(
                    user.id,
                    "Tu possèdes déjà le VIP Nemesis ! 🖤"
                )
            else:
                await self.highrise.send_whisper(
                    user.id,
                    "Le VIP coûte 1000 Gold pour 30 jours. "
                    "Envoie un tip de 1000 Gold a fantaisiebelle pour l'obtenir."
                )

            return

        # ---------------------------------------------
        # HELP
        # ---------------------------------------------

        if lower_command in ["!help", "!aide"]:
            help_message = (
                "🖤 NEMESIS - COMMANDES 🖤\n\n"

                "DANSES :\n"
                "1, 2, 3... : lancer une danse\n"
                "Nom de l'emote : lancer une danse\n"
                "arrêt : arrêter ta danse\n\n"

                "TÉLÉPORTATIONS :\n"
                "piste, porte, vip, f1, bar\n"
                "!position : afficher tes coordonnées\n\n"

                "VIP :\n"
                "!vip : informations VIP\n"
                "Prix : 1000 Gold pour 30 jours\n\n"

                "ADMIN :\n"
                "!kick @pseudo : expulser un membre\n"
                "!ban @pseudo : bannir 24 heures\n"
                "!ban @pseudo 2h : bannir 2 heures\n"
                "!ban @pseudo 7d : bannir 7 jours\n"
                "!unban @pseudo : débannir un membre\n"
                "!mute @pseudo : mute un membre\n"
                "!unmute @pseudo : retirer le mute\n"
                "!freeze @pseudo : immobiliser un membre\n"
                "!unfreeze @pseudo : libérer un membre\n"
                "!punch @pseudo : faire un punch\n"
                "!summom @pseudo: : téléporter un membre vers toi\n"
                "vip @pseudo : téléporter un membre au VIP\n"
                "f1 @pseudo : téléporter un membre à la F1\n"
                "bar @pseudo : téléporter un membre au bar\n"
                "piste @pseudo : téléporter un membre sur la piste\n"
                "porte @pseudo : téléporter un membre à l'entrée\n"
                "arrêt @pseudo : arrêter sa danse\n"
                "12 @pseudo : lancer une danse sur un membre\n"
                "12 all : lancer une danse sur tous les membres\n\n"

                "!infos : informations Nemesis\n"
                "!event : informations événement"
            )

            await self.highrise.send_whisper(
                user.id,
                help_message
            )

            return

        # ---------------------------------------------
        # INFOS
        # ---------------------------------------------

        if lower_command == "!infos":
            await self.highrise.send_whisper(
                user.id,
                "Bienvenue chez Nemesis ! 🖤\n"
                "Une salle chill et conviviale.\n"
                "Respect, bonne ambiance et zéro drama."
            )
            return

        # ---------------------------------------------
        # EVENT
        # ---------------------------------------------

        if lower_command == "!event":
            await self.highrise.send_whisper(
                user.id,
                "Consulte les annonces de Nemesis "
                "pour les informations de l'événement."
            )
            return
