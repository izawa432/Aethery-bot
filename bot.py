from web import start_web
try:
    import audioop
except ImportError:
    audioop = None
import re
import discord
from discord.ext import commands
from discord import app_commands
import os, json, datetime, time, random, io, asyncio
from PIL import Image, ImageDraw, ImageFont, ImageOps

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

try:
    import imageio_ffmpeg
    FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = "ffmpeg"

TOKEN = os.getenv("DISCORD_TOKEN")
OWNER_IDS = [1514524347715555348]  # Izawa
BRAND = "Midnight Dream"
COLOR = 0x8b5cf6

RULES_CHANNEL_ID = 1586737897900351528
INTRO_CHANNEL_ID = 1586738315464278208
ROLES_CHANNEL_ID = 1586739971341951146

CONFIG_FILE = "guilds.json"
GLOBALBAN_FILE = "globalban.json"
LEVEL_FILE = "levels.json"
PREFIX_FILE = "prefixes.json"
DATA_DIR = os.environ.get("DATA_DIR", ".")
os.makedirs(DATA_DIR, exist_ok=True)
CONFIG_FILE = os.path.join(DATA_DIR, CONFIG_FILE)
GLOBALBAN_FILE = os.path.join(DATA_DIR, GLOBALBAN_FILE)
LEVEL_FILE = os.path.join(DATA_DIR, LEVEL_FILE)
PREFIX_FILE = os.path.join(DATA_DIR, PREFIX_FILE)
WARN_FILE = os.path.join(DATA_DIR, "warns.json")

def load_json(file, default):
    if not os.path.exists(file):
        return default
    try:
        with open(file, "r") as f:
            return json.load(f)
    except:
        return default

def save_json(file, data):
    with open(file, "w") as f:
        json.dump(data, f, indent=4)

def load_config(): return load_json(CONFIG_FILE, {})
def save_config(data): save_json(CONFIG_FILE, data)
def get_guild_config(guild_id): return load_config().get(str(guild_id), {})

def is_staff(interaction: discord.Interaction):
    if interaction.user.id in OWNER_IDS: return True
    if not interaction.guild: return False
    if interaction.user.id == interaction.guild.owner_id: return True
    if isinstance(interaction.user, discord.Member) and interaction.user.guild_permissions.administrator:
        return True
    cfg = get_guild_config(interaction.guild_id)
    if not cfg.get("staff_role"): return False
    role = interaction.guild.get_role(int(cfg["staff_role"]))
    return role in interaction.user.roles if role else False

def add_footer(embed):
    embed.set_footer(text=f"made by Izawa • {BRAND} 🌙")
    embed.timestamp = discord.utils.utcnow()
    return embed

def make_embed(title, description=None, color=COLOR):
    return add_footer(discord.Embed(title=title, description=description, color=color))

intents = discord.Intents.default()
intents.members = True
intents.presences = True
intents.message_content = True
intents.voice_states = True

async def get_prefix(bot, message):
    prefixes = ["md!"]
    if message.guild:
        guild_prefix = get_guild_config(message.guild.id).get("prefix")
        if guild_prefix and guild_prefix not in prefixes:
            prefixes.append(guild_prefix)
    user_prefix = load_json(PREFIX_FILE, {}).get(str(message.author.id))
    if user_prefix and user_prefix not in prefixes:
        prefixes.append(user_prefix)
    hasil = []
    for p in prefixes:
        for variasi in [p, p.lower(), p.upper(), p.capitalize()]:
            if variasi not in hasil:
                hasil.append(variasi)
    return hasil

bot = commands.Bot(command_prefix=get_prefix, intents=intents, case_insensitive=True)
tree = bot.tree
webhook_cache = {}
xp_cooldown = {}

# ===== SELF ROLE DATA =====
SELF_ROLES = {
    "🔔 Ping": [("Announcements", "📢", None)],
    "🎮 Hobi": [("Gaming", "🎮", None), ("Music", "🎵", None), ("Art", "🎨", None)],
    "🕹️ Game": [("Roblox", "🧱", None), ("Mobile Legends", "⚔️", None), ("Minecraft", "⛏️", None)],
    "💬 Pronoun": [("He/Him", "💙", None), ("She/Her", "💗", None), ("They/Them", "💜", None)],
    "🎨 Warna": [
        ("Lavender", "💜", 0xb8a9e8), ("Pink", "🌸", 0xffa8c5),
        ("Sky", "🩵", 0x8fd3f4), ("Mint", "🌿", 0x9fe8c1),
        ("Peach", "🍑", 0xffc49b), ("Lemon", "🍋", 0xffe89b),
    ],
}
COLOR_ROLE_NAMES = [name for name, _, _ in SELF_ROLES["🎨 Warna"]]

class SelfRoleButton(discord.ui.Button):
    def __init__(self, role_name, emoji):
        super().__init__(label=role_name, emoji=emoji, style=discord.ButtonStyle.secondary, custom_id=f"selfrole:{role_name}")
        self.role_name = role_name

    async def callback(self, interaction: discord.Interaction):
        cfg = get_guild_config(interaction.guild_id)
        role_id = cfg.get("selfroles", {}).get(self.role_name)
        role = interaction.guild.get_role(int(role_id)) if role_id else None
        if not role:
            return await interaction.response.send_message("❌ Role-nya udah dihapus, lapor Staff ya.", ephemeral=True)
        if role >= interaction.guild.me.top_role:
            return await interaction.response.send_message("❌ Role bot kurang tinggi, lapor Staff ya.", ephemeral=True)
        if role in interaction.user.roles:
            await interaction.user.remove_roles(role, reason="Self role")
            return await interaction.response.send_message(f"➖ Role **{role.name}** dilepas.", ephemeral=True)
        if self.role_name in COLOR_ROLE_NAMES:
            old = [r for r in interaction.user.roles if r.name in COLOR_ROLE_NAMES]
            if old:
                await interaction.user.remove_roles(*old, reason="Ganti warna")
        await interaction.user.add_roles(role, reason="Self role")
        await interaction.response.send_message(f"➕ Kamu dapet role **{role.name}** 🌙", ephemeral=True)

class SelfRoleView(discord.ui.View):
    def __init__(self, items):
        super().__init__(timeout=None)
        for name, emoji, _ in items:
            self.add_item(SelfRoleButton(name, emoji))

@bot.event
async def on_ready():
    print(f"✅ Bot {bot.user} ON!")
    if not getattr(bot, "web_started", False):
        bot.web_started = True
        await start_web(bot)
    print("Files:", os.listdir("."))
    print("yt-dlp:", "OK" if yt_dlp else "BELUM KEINSTALL")
    print("ffmpeg:", FFMPEG_EXE)
    for items in SELF_ROLES.values():
        bot.add_view(SelfRoleView(items))
    try:
        for guild in bot.guilds:
            tree.clear_commands(guild=guild)
            await tree.sync(guild=guild)
        synced = await tree.sync()
        print(f"✅ {len(synced)} command tersinkron global!")
    except Exception as e:
        print(f"Sync error: {e}")

@tree.command(name="setuproles", description="Bikin semua self-role + panel tombolnya (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
async def setuproles(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    guild = interaction.guild
    data = load_config(); gid = str(guild.id)
    data.setdefault(gid, {}).setdefault("selfroles", {})
    saved = data[gid]["selfroles"]
    for category, items in SELF_ROLES.items():
        for name, emoji, color in items:
            role = guild.get_role(int(saved[name])) if saved.get(name) else discord.utils.get(guild.roles, name=name)
            if not role:
                role = await guild.create_role(name=name, color=discord.Color(color) if color else discord.Color.default(), mentionable=(name == "Announcements"), reason="Self role Midnight Dream")
            saved[name] = str(role.id)
    save_config(data)
    await interaction.channel.send(embed=make_embed("🎭 SELF ROLES", "Klik tombol buat ambil role, klik lagi buat lepas.\nWarna cuma bisa pilih satu ya 🌙"))
    for category, items in SELF_ROLES.items():
        lines = []
        for name, emoji, _ in items:
            role = guild.get_role(int(saved[name]))
            lines.append(f"{emoji} {role.mention if role else name}")
        await interaction.channel.send(embed=make_embed(category, "\n".join(lines)), view=SelfRoleView(items))
    await interaction.followup.send("✅ Self-role beres! Cek panelnya di channel ini.", ephemeral=True)

async def get_webhook(channel):
    if channel.id in webhook_cache:
        return webhook_cache[channel.id]
    for wh in await channel.webhooks():
        if wh.user == bot.user:
            webhook_cache[channel.id] = wh
            return wh
    wh = await channel.create_webhook(name=f"{BRAND} Global 🌙")
    webhook_cache[channel.id] = wh
    return wh

def add_xp(message):
    key = (message.guild.id, message.author.id)
    now = time.time()
    if now - xp_cooldown.get(key, 0) < 60:
        return None
    xp_cooldown[key] = now
    data = load_json(LEVEL_FILE, {})
    gid, uid = str(message.guild.id), str(message.author.id)
    data.setdefault(gid, {}).setdefault(uid, {"xp": 0, "level": 1})
    user = data[gid][uid]
    user["xp"] += random.randint(15, 25)
    need = user["level"] * 100
    leveled = False
    while user["xp"] >= need:
        user["xp"] -= need; user["level"] += 1; need = user["level"] * 100; leveled = True
    save_json(LEVEL_FILE, data)
    return user["level"] if leveled else None

@bot.event
async def on_message(message):
    if message.author.bot or message.webhook_id or not message.guild:
        return
    if await cek_automod(message):
        return
    level = add_xp(message)
    if level:
        cfg_lvl = get_guild_config(message.guild.id)
        roles_baru = await give_level_roles(message.author, cfg_lvl, level)
        ch_lvl = message.guild.get_channel(int(cfg_lvl["level_channel"])) if cfg_lvl.get("level_channel") else None
        await (ch_lvl or message.channel).send(tr({"language": get_user_lang(message.author.id)}, "level_up", user=message.author.mention, level=level, brand=BRAND) + (tr({"language": get_user_lang(message.author.id)}, "got_role", roles=", ".join(r.mention for r in roles_baru)) if roles_baru else ""))
    cfg = get_guild_config(message.guild.id)
    if not cfg.get("global_channel") or message.channel.id != int(cfg["global_channel"]):
        await bot.process_commands(message); return
    if message.author.id in load_json(GLOBALBAN_FILE, []):
        try:
            await message.delete(); await message.author.send("❌ Kamu di-globalban, gak bisa chat di Global Chat.")
        except:
            pass
        return
    if not message.content and not message.attachments:
        return
    for guild_id_str, gcfg in load_config().items():
        if guild_id_str == str(message.guild.id) or not gcfg.get("global_channel"):
            continue
        channel = bot.get_channel(int(gcfg["global_channel"]))
        if not channel:
            continue
        try:
            webhook = await get_webhook(channel)
            content = message.content
            if message.attachments:
                links = "\n".join(a.url for a in message.attachments)
                content = f"{content}\n{links}" if content else links
            await webhook.send(content=content[:2000], username=f"{message.author.display_name} • {message.guild.name}", avatar_url=message.author.display_avatar.url, allowed_mentions=discord.AllowedMentions.none())
        except Exception as e:
            print(f"Global chat error: {e}")
    await bot.process_commands(message)

# ===== AUTOROLE =====
def get_autoroles(guild_id):
    return get_guild_config(guild_id).get("autoroles", [])

async def apply_autoroles(member):
    if member.bot:
        return
    for role_id in get_autoroles(member.guild.id):
        role = member.guild.get_role(int(role_id))
        if not role or role >= member.guild.me.top_role:
            continue
        try:
            await member.add_roles(role, reason="Autorole Midnight Dream")
        except Exception as e:
            print(f"Autorole error {role.name}: {e}")

@tree.command(name="autorole", description="Atur autorole member baru (Admin Only)")
@app_commands.describe(aksi="add / remove / list", role="Role-nya (kosongin kalau list)")
@app_commands.choices(aksi=[
    app_commands.Choice(name="add - tambah autorole", value="add"),
    app_commands.Choice(name="remove - hapus autorole", value="remove"),
    app_commands.Choice(name="list - lihat autorole", value="list"),
])
@app_commands.checks.has_permissions(administrator=True)
async def autorole(interaction: discord.Interaction, aksi: app_commands.Choice[str], role: discord.Role = None):
    data = load_config(); gid = str(interaction.guild_id)
    data.setdefault(gid, {}).setdefault("autoroles", [])
    roles = data[gid]["autoroles"]
    if aksi.value == "list":
        if not roles:
            return await interaction.response.send_message("❌ Belum ada autorole. Tambah pakai `/autorole add @role`", ephemeral=True)
        lines = [(interaction.guild.get_role(int(rid)).mention if interaction.guild.get_role(int(rid)) else f"`{rid}` (role udah dihapus)") for rid in roles]
        return await interaction.response.send_message(embed=make_embed("🎭 AUTOROLE", "Member baru otomatis dapet:\n" + "\n".join(lines)), ephemeral=True)
    if not role:
        return await interaction.response.send_message("❌ Pilih role-nya dulu!", ephemeral=True)
    if role.is_default():
        return await interaction.response.send_message("❌ @everyone nggak bisa jadi autorole.", ephemeral=True)
    if role >= interaction.guild.me.top_role:
        return await interaction.response.send_message(f"❌ Role {role.mention} lebih tinggi / sama kayak role bot. Naikin role bot di **Server Settings > Roles** dulu ya.", ephemeral=True)
    if aksi.value == "add":
        if str(role.id) in roles:
            return await interaction.response.send_message(f"❌ {role.mention} udah jadi autorole.", ephemeral=True)
        roles.append(str(role.id)); save_config(data)
        await interaction.response.send_message(f"✅ {role.mention} sekarang jadi autorole. Member baru langsung dapet role ini.")
    elif aksi.value == "remove":
        if str(role.id) not in roles:
            return await interaction.response.send_message(f"❌ {role.mention} bukan autorole.", ephemeral=True)
        roles.remove(str(role.id)); save_config(data)
        await interaction.response.send_message(f"✅ {role.mention} dihapus dari autorole.")

# ===== WELCOME / GOODBYE =====
def load_font(size):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "font.ttf", "arialbd.ttf"]:
        try:
            return ImageFont.truetype(p, size)
        except:
            pass
    try:
        return ImageFont.load_default(size=size)
    except:
        return ImageFont.load_default()

async def make_welcome_card(member):
    W, H = 1024, 450
    bg = Image.new("RGB", (W, H)); draw_bg = ImageDraw.Draw(bg)
    for y in range(H):
        draw_bg.line([(0, y), (W, y)], fill=(int(30 + 60 * y / H), int(10 + 20 * y / H), int(60 + 80 * y / H)))
    for _ in range(120):
        x, y, s = random.randint(0, W), random.randint(0, H), random.randint(1, 3)
        draw_bg.ellipse([x, y, x + s, y + s], fill=(255, 255, 255))
    bg = Image.alpha_composite(bg.convert("RGBA"), Image.new("RGBA", (W, H), (0, 0, 0, 70)))
    draw = ImageDraw.Draw(bg)
    avatar = Image.open(io.BytesIO(await member.display_avatar.replace(size=256, format="png").read())).convert("RGBA").resize((190, 190))
    mask = Image.new("L", (190, 190), 0); ImageDraw.Draw(mask).ellipse([0, 0, 190, 190], fill=255)
    ax, ay = (W - 190) // 2, 35
    draw.ellipse([ax - 6, ay - 6, ax + 196, ay + 196], fill=(255, 255, 255, 255))
    bg.paste(avatar, (ax, ay), mask)
    draw.text((W // 2, 295), "WELCOME", font=load_font(56), fill="white", anchor="ma", stroke_width=3, stroke_fill="black")
    draw.text((W // 2, 365), member.name.upper(), font=load_font(34), fill="white", anchor="ma", stroke_width=2, stroke_fill="black")
    buf = io.BytesIO(); bg.convert("RGB").save(buf, format="PNG"); buf.seek(0)
    return discord.File(buf, filename="welcome.png")

def find_welcome_bg():
    for name in ["welcome_bg.png", "welcome_bg.jpg", "welcome_bg.jpeg", "welcome_bg.webp"]:
        if os.path.exists(name):
            return name
    for name in os.listdir("."):
        if name.lower().startswith("welcome_bg"):
            return name
    return None

async def send_welcome(channel, member):
    guild = member.guild
    rules, intro, roles = guild.get_channel(RULES_CHANNEL_ID), guild.get_channel(INTRO_CHANNEL_ID), guild.get_channel(ROLES_CHANNEL_ID)
    desc = f"💞 **Welcome to {guild.name}**\n\n≫ check\n📖 {rules.mention if rules else '#rules'}\n🌸 {intro.mention if intro else '#introduction'}\n🌸 {roles.mention if roles else '#self-roles'}\n🍰 `thank you 4 joining`"
    embed = discord.Embed(description=desc, color=COLOR)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=f"୨୧ We now have {guild.member_count} members!")
    embed.timestamp = discord.utils.utcnow()
    bg_file = find_welcome_bg()
    if bg_file:
        filename = f"welcome_bg{os.path.splitext(bg_file)[1].lower() or '.png'}"
        file = discord.File(bg_file, filename=filename); embed.set_image(url=f"attachment://{filename}")
    else:
        file = await make_welcome_card(member); embed.set_image(url="attachment://welcome.png")
    await channel.send(content=f"Welcome {member.mention} 🌙", embed=embed, file=file)

@bot.event
async def on_member_join(member):
    await apply_autoroles(member)
    cfg = get_guild_config(member.guild.id)
    if cfg.get("welcome_channel"):
        channel = bot.get_channel(int(cfg["welcome_channel"]))
        if channel:
            try:
                await send_welcome(channel, member)
            except Exception as e:
                print(f"Welcome error: {e}")
                await channel.send(f"🌙 selamat datang {member.mention} to **{member.guild.name}**!")
    try:
        await member.send(f"🌙 Halo {member.name}! Selamat datang di {member.guild.name}!")
    except:
        pass

@bot.event
async def on_member_remove(member):
    cfg = get_guild_config(member.guild.id)
    channel_id = cfg.get("goodbye_channel") or cfg.get("welcome_channel")
    if not channel_id:
        return
    channel = bot.get_channel(int(channel_id))
    if not channel:
        return
    embed = discord.Embed(description=f"💔 **{member.display_name}** left the server...\n`thank you 4 staying with us`", color=0xe74c3c)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=f"୨୧ We now have {member.guild.member_count} members!")
    embed.timestamp = discord.utils.utcnow()
    try:
        await channel.send(embed=embed)
    except Exception as e:
        print(f"Goodbye error: {e}")

@tree.command(name="greeting", description="Tes greeting welcome")
@app_commands.describe(member="Siapa yang mau dites? (opsional)")
async def greeting(interaction: discord.Interaction, member: discord.Member = None):
    await interaction.response.defer()
    await send_welcome(interaction.channel, member or interaction.user)
    await interaction.followup.send("✅", ephemeral=True)

@tree.command(name="cekbg", description="Cek file background ada atau nggak")
async def cekbg(interaction: discord.Interaction):
    await interaction.response.send_message(f"Background ketemu: `{find_welcome_bg()}`\n```\n" + "\n".join(sorted(os.listdir('.'))) + "\n```", ephemeral=True)

# ===== EMBED =====
@tree.command(name="embed", description="Bikin embed pengumuman (Staff Only)")
@app_commands.describe(judul="Judul embed", isi="Isi embed, pakai \\n buat baris baru", channel="Channel tujuan (kosongin = channel ini)", warna="Warna hex, contoh: 8b5cf6", gambar="Link gambar / banner (opsional)", mention="Mention everyone?")
@app_commands.checks.has_permissions(manage_messages=True)
async def embed_cmd(interaction: discord.Interaction, judul: str, isi: str, channel: discord.TextChannel = None, warna: str = None, gambar: str = None, mention: bool = False):
    channel = channel or interaction.channel
    try:
        color = int(warna.replace("#", ""), 16) if warna else COLOR
    except:
        return await interaction.response.send_message("❌ Warna hex-nya salah. Contoh: `8b5cf6`", ephemeral=True)
    embed = make_embed(judul, isi.replace("\\n", "\n"), color)
    if gambar:
        if not gambar.startswith("http"):
            return await interaction.response.send_message("❌ Gambar harus berupa link `https://...`", ephemeral=True)
        embed.set_image(url=gambar)
    try:
        await channel.send(content="@everyone" if mention else None, embed=embed)
    except Exception as e:
        return await interaction.response.send_message(f"❌ Gagal kirim ke {channel.mention}: {e}", ephemeral=True)
    await interaction.response.send_message(f"✅ Embed terkirim ke {channel.mention}", ephemeral=True)

# ===== GLOBAL CHAT =====
@tree.command(name="setupglobal", description="Sambungin channel ini ke Global Chat (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
async def setupglobal(interaction: discord.Interaction, channel: discord.TextChannel):
    perms = channel.permissions_for(interaction.guild.me)
    if not perms.manage_webhooks or not perms.send_messages:
        return await interaction.response.send_message("❌ Bot butuh **Manage Webhooks** dan **Send Messages** di channel itu!", ephemeral=True)
    data = load_config(); data.setdefault(str(interaction.guild_id), {})["global_channel"] = str(channel.id); save_config(data)
    total = sum(1 for v in data.values() if v.get("global_channel"))
    await interaction.response.send_message(embed=make_embed("🌐 GLOBAL CHAT AKTIF!", f"{channel.mention} sekarang nyambung ke **{total} server** secara realtime!", 0x2ecc71))
    await channel.send(f"🌙 **Server ini baru aja nyambung ke {BRAND} Global Chat!** Halo semuanya 👋")

@tree.command(name="removeglobal", description="Putusin server ini dari Global Chat (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
async def removeglobal(interaction: discord.Interaction):
    data = load_config(); gid = str(interaction.guild_id)
    if gid in data and "global_channel" in data[gid]:
        del data[gid]["global_channel"]; save_config(data)
        await interaction.response.send_message("✅ Server ini udah diputus dari Global Chat.", ephemeral=True)
    else:
        await interaction.response.send_message("❌ Server ini belum nyambung ke Global Chat.", ephemeral=True)


@tree.command(name="globalsetup", description="Sambungin channel ini ke Global Chat (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
async def globalsetup_cmd(interaction: discord.Interaction, channel: discord.TextChannel):
    await setupglobal_cmd(interaction, channel)

@tree.command(name="globaloff", description="Putusin server ini dari Global Chat (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
async def globaloff_cmd(interaction: discord.Interaction):
    await removeglobal_cmd(interaction)

@tree.command(name="globalinfo", description="Lihat server yang nyambung Global Chat")
async def globalinfo(interaction: discord.Interaction):
    lines = []
    for gid, cfg in load_config().items():
        if cfg.get("global_channel"):
            guild = bot.get_guild(int(gid))
            if guild:
                lines.append(f"🌐 **{guild.name}** ({guild.member_count} member)" + (" 👈 server ini" if gid == str(interaction.guild_id) else ""))
    embed = make_embed(f"🌙 {BRAND.upper()} GLOBAL NETWORK", "\n".join(lines) if lines else "Belum ada server yang nyambung. Ketik `/setupglobal` dulu!")
    embed.add_field(name="Total Server Nyambung", value=f"{len(lines)} server", inline=False)
    await interaction.response.send_message(embed=embed)

@tree.command(name="globalban", description="Ban orang dari Global Chat (Staff Only)")
async def globalban(interaction: discord.Interaction, user_id: str, alasan: str = "Toxic di Global Chat"):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    if not user_id.isdigit():
        return await interaction.response.send_message("❌ ID-nya harus angka.", ephemeral=True)
    banned = load_json(GLOBALBAN_FILE, [])
    if int(user_id) not in banned:
        banned.append(int(user_id)); save_json(GLOBALBAN_FILE, banned)
    await interaction.response.send_message(f"🔨 User `{user_id}` di-globalban. Alasan: {alasan}")

@tree.command(name="globalunban", description="Cabut globalban (Staff Only)")
async def globalunban(interaction: discord.Interaction, user_id: str):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    if not user_id.isdigit():
        return await interaction.response.send_message("❌ ID-nya harus angka.", ephemeral=True)
    banned = load_json(GLOBALBAN_FILE, [])
    if int(user_id) in banned:
        banned.remove(int(user_id)); save_json(GLOBALBAN_FILE, banned)
    await interaction.response.send_message(f"✅ Globalban `{user_id}` dicabut.")

@tree.command(name="announce", description="Pengumuman ke Global Chat semua server (Staff Only)")
async def announce(interaction: discord.Interaction, judul: str, isi: str):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    embed = make_embed(f"📢 {judul}", isi, 0xf1c40f)
    embed.add_field(name="Dari Server", value=interaction.guild.name, inline=True)
    embed.add_field(name="Oleh", value=interaction.user.display_name, inline=True)
    terkirim = 0
    for cfg in load_config().values():
        if cfg.get("global_channel"):
            ch = bot.get_channel(int(cfg["global_channel"]))
            if ch:
                try:
                    await ch.send(embed=embed); terkirim += 1
                except:
                    pass
    await interaction.response.send_message(f"✅ Pengumuman terkirim ke **{terkirim} server**!", ephemeral=True)

# ===== SETUP =====
@tree.command(name="setup", description="Setting bot untuk server ini (Admin Only)")
@app_commands.describe(welcome="Channel welcome", laporan="Channel laporan buat Staff", staff_role="Role Staff / Moderator", goodbye="Channel goodbye (kosongin = ikut channel welcome)")
@app_commands.checks.has_permissions(administrator=True)
async def setup(interaction: discord.Interaction, welcome: discord.TextChannel, laporan: discord.TextChannel, staff_role: discord.Role, goodbye: discord.TextChannel = None):
    data = load_config(); gid = str(interaction.guild_id); old = data.get(gid, {})
    data[gid] = {"welcome_channel": str(welcome.id), "goodbye_channel": str(goodbye.id) if goodbye else str(welcome.id), "laporan_channel": str(laporan.id), "staff_role": str(staff_role.id)}
    for key in ["global_channel", "autoroles", "selfroles", "prefix", "log_channel", "level_channel", "voice_xp", "level_enabled", "automod"]:
        if old.get(key):
            data[gid][key] = old[key]
    save_config(data)
    embed = make_embed("✅ SETUP BERHASIL!", f"Bot udah di-setting untuk **{interaction.guild.name}**", 0x2ecc71)
    embed.add_field(name="📢 Welcome", value=welcome.mention, inline=False)
    embed.add_field(name="💔 Goodbye", value=(goodbye or welcome).mention, inline=False)
    embed.add_field(name="🚨 Laporan", value=laporan.mention, inline=False)
    embed.add_field(name="🛡️ Staff Role", value=staff_role.mention, inline=False)
    await interaction.response.send_message(embed=embed)


@tree.command(name="levelsetup", description="Atur sistem level & XP server ini (Admin Only)")
@app_commands.describe(channel="Channel pengumuman naik level", xp_voice="XP per menit di voice (default 10)", aktif="Sistem level nyala atau mati")
@app_commands.checks.has_permissions(administrator=True)
async def levelsetup(interaction: discord.Interaction, channel: discord.TextChannel = None, xp_voice: int = None, aktif: bool = None):
    data = load_config(); gid = str(interaction.guild_id)
    cfg = data.setdefault(gid, {})
    if channel: cfg["level_channel"] = str(channel.id)
    if xp_voice is not None: cfg["voice_xp"] = max(0, xp_voice)
    if aktif is not None: cfg["level_enabled"] = aktif
    save_config(data)
    ch = interaction.guild.get_channel(int(cfg["level_channel"])) if cfg.get("level_channel") else None
    embed = make_embed("⭐ LEVEL SETUP", f"Setting level untuk **{interaction.guild.name}**", 0x8b5cf6)
    embed.add_field(name="📢 Channel pengumuman", value=ch.mention if ch else "Channel sistem server", inline=False)
    embed.add_field(name="🎙️ XP voice", value=f"{cfg.get('voice_xp', 10)} XP / menit", inline=False)
    embed.add_field(name="🔛 Status", value="Aktif" if cfg.get("level_enabled", True) else "Mati", inline=False)
    await interaction.response.send_message(embed=embed)


def total_xp(u):
    return 50 * u["level"] * (u["level"] - 1) + u["xp"]

@tree.command(name="rank", description="Lihat level & XP kamu atau member lain")
@app_commands.describe(member="Member yang mau dicek (kosongin buat diri sendiri)")
async def rank(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    data = load_json(LEVEL_FILE, {}).get(str(interaction.guild_id), {})
    u = data.get(str(member.id), {"xp": 0, "level": 1})
    need = u["level"] * 100
    urutan = sorted(data.items(), key=lambda kv: total_xp(kv[1]), reverse=True)
    posisi = next((i + 1 for i, (uid, _) in enumerate(urutan) if uid == str(member.id)), "-")
    bar = "🟪" * int(u["xp"] / need * 10) + "⬛" * (10 - int(u["xp"] / need * 10))
    embed = make_embed(f"⭐ RANK {member.display_name}", f"Di {BRAND}", 0x8b5cf6)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="🏆 Peringkat", value=f"#{posisi}", inline=True)
    embed.add_field(name="📈 Level", value=str(u["level"]), inline=True)
    embed.add_field(name="✨ Total XP", value=str(total_xp(u)), inline=True)
    embed.add_field(name="🎯 Progress", value=f"{bar} {u['xp']}/{need} XP ke Level {u['level'] + 1}", inline=False)
    await interaction.response.send_message(embed=embed)

# ===== TICKET =====
@tree.command(name="ticket", description="Bikin ticket untuk lapor / tanya staff")
async def ticket(interaction: discord.Interaction, alasan: str):
    cfg = get_guild_config(interaction.guild_id); guild = interaction.guild
    existing = discord.utils.get(guild.text_channels, name=f"ticket-{interaction.user.name.lower()}")
    if existing:
        return await interaction.response.send_message(f"❌ Kamu udah punya ticket: {existing.mention}", ephemeral=True)
    staff_role = guild.get_role(int(cfg["staff_role"])) if cfg.get("staff_role") else None
    overwrites = {guild.default_role: discord.PermissionOverwrite(read_messages=False), interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True)}
    if staff_role:
        overwrites[staff_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
    channel = await guild.create_text_channel(f"ticket-{interaction.user.name}", overwrites=overwrites)
    await channel.send(content=staff_role.mention if staff_role else "", embed=make_embed("🎫 Ticket Baru", f"**Dari:** {interaction.user.mention}\n**Alasan:** {alasan}\n\nStaff bisa tutup pakai `/closeticket`"))
    await interaction.response.send_message(f"✅ Ticket dibuat! Ke {channel.mention}", ephemeral=True)

@tree.command(name="closeticket", description="Tutup ticket ini (Staff Only)")
async def closeticket(interaction: discord.Interaction):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    if not interaction.channel.name.startswith("ticket-"):
        return await interaction.response.send_message("❌ Ini bukan channel ticket.", ephemeral=True)
    await interaction.response.send_message("🔒 Ticket ditutup dalam 5 detik...")
    await discord.utils.sleep_until(discord.utils.utcnow() + datetime.timedelta(seconds=5))
    await interaction.channel.delete()

# ===== INFO & FUN =====
@tree.command(name="ping", description="Cek kecepatan bot")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(embed=make_embed("🌙 Pong!", f"Latency: **{round(bot.latency * 1000)}ms**"))

@tree.command(name="avatar", description="Lihat avatar member")
async def avatar(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    embed = make_embed(f"🖼️ Avatar {member.display_name}"); embed.set_image(url=member.display_avatar.url)
    await interaction.response.send_message(embed=embed)

@tree.command(name="level", description="Lihat level kamu")
async def level_cmd(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    data = load_json(LEVEL_FILE, {}).get(str(interaction.guild_id), {}).get(str(member.id), {"xp": 0, "level": 1})
    need = data["level"] * 100
    bar = "█" * int(data["xp"] / need * 10) + "░" * (10 - int(data["xp"] / need * 10))
    embed = make_embed(f"🌙 Level {member.display_name}", f"**Level {data['level']}**\n`{bar}` {data['xp']}/{need} XP")
    embed.set_thumbnail(url=member.display_avatar.url)
    await interaction.response.send_message(embed=embed)

@tree.command(name="leaderboard", description="Top 10 level di server ini")
async def leaderboard(interaction: discord.Interaction):
    data = load_json(LEVEL_FILE, {}).get(str(interaction.guild_id), {})
    top = sorted(data.items(), key=lambda x: total_xp(x[1]), reverse=True)[:10]
    lines = [f"**{i}.** <@{uid}> - Level {v['level']} ({total_xp(v)} XP)" for i, (uid, v) in enumerate(top, 1)]
    await interaction.response.send_message(embed=make_embed(f"🏆 Leaderboard {BRAND}", "\n".join(lines) if lines else "Belum ada data, chat dulu yuk!"))

@tree.command(name="rules", description="Lihat rules server")
async def rules(interaction: discord.Interaction):
    desc = (
        "**halo, welcome to Midnight Dream 💞**\n"
        "biar servernya tetap nyaman buat semua, tolong ikuti rules ini ya:\n\n"
        "### 🌸 respect each other\n"
        "- dilarang toxic, bullying, rasis, SARA, dan ngejek fisik / pribadi orang\n"
        "- beda pendapat boleh, ribut jangan\n"
        "- jangan bawa drama dari luar ke server ini\n\n"
        "### 🍰 keep it clean\n"
        "- dilarang NSFW, gore, dan konten 18+ dalam bentuk apapun\n"
        "- username & foto profil juga harus aman ya\n"
        "- jaga bahasa, santai boleh tapi tetap sopan\n\n"
        "### ✨ no spam & promo\n"
        "- dilarang spam chat, emoji, stiker, dan mention `@everyone` / `@here`\n"
        "- dilarang promosi server lain, jualan, dan sebar link invite tanpa izin staff\n"
        "- dilarang scam / phising, ini langsung ban\n\n"
        "### 🎧 voice channel\n"
        "- dilarang earrape dan teriak-teriak\n"
        "- jangan ganggu yang lagi ngobrol, mau join silakan asal sopan\n\n"
        "### 🔒 privasi\n"
        "- dilarang sebar foto, nomor, alamat, atau data pribadi orang lain tanpa izin\n"
        "- dilarang impersonate staff / member lain\n\n"
        "### 📌 lainnya\n"
        "- chat sesuai channel-nya ya, jangan OOT berlebihan\n"
        "- ikuti Discord TOS\n"
        "- keputusan staff bersifat final, kalau nggak setuju bisa appeal lewat ticket\n\n"
        "### ⚠️ sanksi\n"
        "warning → mute → kick → ban\n"
        "tergantung pelanggarannya, staff bisa langsung ban kalau berat.\n\n"
        "### 🎫 butuh bantuan?\n"
        "lapor member: `/lapor`\n"
        "tanya staff: `/ticket`\n\n"
        "`thank you 4 reading, enjoy your stay 🌙`"
    )
    await interaction.response.send_message(embed=make_embed(f"🌙 {BRAND.upper()} — RULES", desc, 0xe74c3c))

def help_embed_id(kategori, prefix):
    if kategori == "member":
        return make_embed(f"🌙 {BRAND.upper()} - MEMBER",
            "`/ticket` - bikin ticket buat lapor / tanya staff\n"
            "`/lapor` - lapor member yang melanggar rules\n"
            "`/userinfo` - lihat info member\n"
            "`/serverinfo` - lihat info server ini\n"
            "`/rules` - lihat rules server\n"
            "`/ping` - cek kecepatan bot\n"
            "`/avatar` - lihat avatar member\n"
            "`/greeting` - tes kartu welcome\n"
            "`/level` - lihat level & XP kamu\n"
            "`/leaderboard` - top 10 level di server\n"
            "`/globalinfo` - server yang nyambung Global Chat\n"
            "`/myprefix` - atur prefix musik kamu sendiri\n"
            "`/help` - lihat list ini")
    if kategori == "game":
        return make_embed(f"\U0001F9E0 {BRAND.upper()} - TEBAK-TEBAKAN",
            "`/tebak` - kuis tebak-tebakan Tensura, 153 soal\n"
            "`/tebaktop` - leaderboard skor tebak-tebakan")
    if kategori == "musik_slash":
        return make_embed(f"🎵 {BRAND.upper()} - MUSIK (SLASH)",
            "`/play` - putar lagu dari judul / link\n"
            "`/skip` - lewati lagu yang lagi main\n"
            "`/pause` - pause lagu\n"
            "`/resume` - lanjutin lagu yang di-pause\n"
            "`/stop` - stop musik, bot keluar voice\n"
            "`/queue` - lihat antrian lagu\n"
            "`/nowplaying` - lagu yang lagi main\n"
            "`/loop` - ulang lagu / antrian\n"
            "`/shuffle` - acak antrian\n"
            "`/volume` - atur volume 1-100")
    if kategori == "musik_prefix":
        return make_embed(f"🎵 {BRAND.upper()} - MUSIK (PREFIX)",
            f"Prefix kamu: `{prefix}` (kapital / kecil bebas)\n\n"
            f"`{prefix}p` - putar lagu (play)\n"
            f"`{prefix}s` - skip lagu\n"
            f"`{prefix}pa` - pause\n"
            f"`{prefix}r` - resume\n"
            f"`{prefix}st` - stop\n"
            f"`{prefix}q` - lihat antrian (queue)\n"
            f"`{prefix}np` - lagu yang lagi main\n"
            f"`{prefix}l 3` - loop lagu 3x, `{prefix}l queue` loop antrian, `{prefix}l off` matiin\n"
            f"`{prefix}sh` - acak antrian (shuffle)\n"
            f"`{prefix}v 80` - atur volume")
    if kategori == "global":
        return make_embed(f"🌐 {BRAND.upper()} - GLOBAL CHAT",
            "Chat aja di `#global-chat`, otomatis nyambung realtime ke semua server partner!\n\n"
            "`/globalinfo` - lihat server yang nyambung")
    if kategori == "staff":
        return make_embed(f"🛡️ {BRAND.upper()} - STAFF",
            "`/mute` - mute member\n"
            "`/kick` - kick member\n"
            "`/ban` - ban member\n"
            "`/clear` - hapus chat\n"
            "`/purge` - hapus chat (sama kayak clear)\n"
            "`/timeout` - timeout member\n"
            "`/untimeout` - cabut timeout\n"
            "`/unban` - unban pakai ID\n"
            "`/warn` - kasih peringatan\n"
            "`/warnings` - lihat warn member\n"
            "`/clearwarnings` - hapus warn member\n"
            "`/cekbg` - cek file background welcome\n"
            "`/embed` - bikin embed pengumuman\n"
            "`/announce` - pengumuman ke semua server Global Chat\n"
            "`/globalban` - ban orang dari Global Chat\n"
            "`/globalunban` - cabut globalban\n"
            "`/closeticket` - tutup ticket")
    if kategori == "admin":
        return make_embed(f"👑 {BRAND.upper()} - ADMIN",
            "`/setup` - setting welcome, laporan, staff role\n"
            "`/setupglobal` - sambungin channel ke Global Chat\n"
            "`/removeglobal` - putusin dari Global Chat\n"
            "`/autorole` - role otomatis buat member baru\n"
            "`/setuproles` - bikin self-role + panel tombol\n"
            "`/setprefix` - ganti prefix musik server\n"
            "`/setwelcome` - atur channel welcome\n"
            "`/setlevelchannel` - atur channel level\n"
            "`/setlevelrole` - role hadiah level\n"
            "`/dellevelrole` - hapus role hadiah level\n"
            "`/setlog` - atur channel log\n"
            "`/automod` - filter link/caps/spam/kata\n"
            "`/globalsetup` - sambungin Global Chat\n"
            "`/globaloff` - putusin Global Chat")
    return make_embed(f"🌙 {BRAND.upper()} - HELP",
        "Halo! Pilih kategori di menu bawah buat lihat command-nya ya 👇\n\n"
        "👤 **Member** - command buat semua orang\n"
        "\U0001F9E0 **Game** - kuis tebak-tebakan Tensura\n"
        "🎵 **Musik (Slash)** - musik pakai `/`\n"
        "🎵 **Musik (Prefix)** - musik pakai prefix kamu\n"
        "🌐 **Global Chat** - chat antar server\n"
        "🛡️ **Staff** - khusus staff\n"
        "👑 **Admin** - khusus admin")


def help_embed_en(kategori, prefix):
    if kategori == "member":
        return make_embed(f"👤 {BRAND.upper()} - MEMBER",
            "`/level` - check your level & XP\n"
            "`/leaderboard` - top 10 levels in this server\n"
            "`/levelroles` - level role rewards\n"
            "`/globalinfo` - servers connected to Global Chat\n"
            "`/myprefix` - set your own music prefix\n"
            "`/help` - this list")
    if kategori == "game":
        return make_embed(f"🧩 {BRAND.upper()} - QUIZ",
            "`/tebak` - Tensura guessing quiz, 153 questions\n"
            "`/tebaktop` - quiz score leaderboard")
    if kategori == "musik_slash":
        return make_embed(f"🎵 {BRAND.upper()} - MUSIC (SLASH)",
            "`/play` - play a song by title / link\n"
            "`/skip` - skip the current song\n"
            "`/pause` - pause\n"
            "`/resume` - resume\n"
            "`/stop` - stop music, leave voice\n"
            "`/queue` - view the queue\n"
            "`/nowplaying` - current song\n"
            "`/loop` - loop song / queue\n"
            "`/shuffle` - shuffle the queue\n"
            "`/volume` - set volume 1-100")
    if kategori == "musik_prefix":
        return make_embed(f"🎵 {BRAND.upper()} - MUSIC (PREFIX)",
            f"Your prefix: `{prefix}` (case doesn't matter)\n\n"
            f"`{prefix}p` - play a song (play)\n"
            f"`{prefix}s` - skip\n"
            f"`{prefix}pa` - pause\n"
            f"`{prefix}r` - resume\n"
            f"`{prefix}st` - stop\n"
            f"`{prefix}q` - view the queue\n"
            f"`{prefix}np` - current song\n"
            f"`{prefix}l 3` - loop 3x, `{prefix}l queue` loop queue, `{prefix}l off` turn off\n"
            f"`{prefix}sh` - shuffle\n"
            f"`{prefix}v 80` - set volume")
    if kategori == "global":
        return make_embed(f"🌐 {BRAND.upper()} - GLOBAL CHAT",
            "Just chat in `#global-chat`, messages relay in realtime to all partner servers.\n\n"
            "`/globalinfo` - see connected servers")
    if kategori == "staff":
        return make_embed(f"🛡️ {BRAND.upper()} - STAFF",
            "`/warn` `@user` `reason` - warn a member\n"
            "`/warnings` `@user` - view warnings\n"
            "`/clearwarnings` `@user` - clear warnings\n"
            "`/timeout` `@user` `minutes` - timeout a member\n"
            "`/untimeout` `@user` - remove timeout\n"
            "`/kick` `@user` - kick a member\n"
            "`/ban` `@user` - ban a member\n"
            "`/unban` `user_id` - unban\n"
            "`/purge` `amount` - delete messages")
    if kategori == "admin":
        return make_embed(f"👑 {BRAND.upper()} - ADMIN",
            "`/setlanguage` - your language: english / indonesia\n"
            "`/setwelcome` `#channel` - set welcome channel\n"
            "`/setlevelchannel` `#channel` - set level-up channel\n"
            "`/setlevelrole` `level` `@role` - set a level role reward\n"
            "`/dellevelrole` `level` - remove a level role reward\n"
            "`/setprefix` - set server music prefix\n"
            "`/setlog` `#channel` - set log channel\n"
            "`/automod` - anti-link / anti-spam settings\n"
            "`/globalsetup` - connect this server to Global Chat\n"
            "`/globaloff` - disconnect from Global Chat")
    return make_embed(f"🌙 {BRAND.upper()} - HELP",
        f"Hi! Pick a category below. Music prefix: `{prefix}`\n\n"
        "👤 **Member** - commands for everyone\n"
        "🧩 **Game** - Tensura guessing quiz\n"
        "🎵 **Music (Slash)** - music with `/`\n"
        "🎵 **Music (Prefix)** - music with your prefix\n"
        "🌐 **Global Chat** - chat across servers\n"
        "🛡️ **Staff** - staff only\n"
        "👑 **Admin** - admins only")

def help_embed(kategori, prefix, lang="id"):
    return help_embed_en(kategori, prefix) if lang == "en" else help_embed_id(kategori, prefix)

class HelpSelect(discord.ui.Select):
    def __init__(self, owner_id, prefix, lang="id"):
        self.owner_id = owner_id
        self.prefix = prefix
        self.lang = lang
        options = [
            discord.SelectOption(label="Beranda", value="home", emoji="🌙", description="Balik ke menu utama"),
            discord.SelectOption(label="Member", value="member", emoji="👤", description="Command buat semua orang"),
            discord.SelectOption(label="Game", value="game", emoji="\U0001F9E0"),
            discord.SelectOption(label="Musik (Slash)", value="musik_slash", emoji="🎵", description="Musik pakai /"),
            discord.SelectOption(label="Musik (Prefix)", value="musik_prefix", emoji="🎧", description="Musik pakai prefix kamu"),
            discord.SelectOption(label="Global Chat", value="global", emoji="🌐", description="Chat antar server"),
            discord.SelectOption(label="Staff", value="staff", emoji="🛡️", description="Khusus staff"),
            discord.SelectOption(label="Admin", value="admin", emoji="👑", description="Khusus admin"),
        ]
        if lang == "en":
            options = [
                discord.SelectOption(label="Home", value="home", emoji="🌙", description="Back to the main menu"),
                discord.SelectOption(label="Member", value="member", emoji="👤", description="Commands for everyone"),
                discord.SelectOption(label="Game", value="game", emoji="🧩", description="Tensura guessing quiz"),
                discord.SelectOption(label="Music (Slash)", value="musik_slash", emoji="🎵", description="Music with /"),
                discord.SelectOption(label="Music (Prefix)", value="musik_prefix", emoji="🎵", description="Music with your prefix"),
                discord.SelectOption(label="Global Chat", value="global", emoji="🌐", description="Chat across servers"),
                discord.SelectOption(label="Staff", value="staff", emoji="🛡️", description="Staff only"),
                discord.SelectOption(label="Admin", value="admin", emoji="👑", description="Admins only"),
            ]
        super().__init__(placeholder="Pick a command category..." if lang == "en" else "Pilih kategori command...", options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(("❌ This help menu belongs to someone else, type `/help` yourself." if self.lang == "en" else "❌ Ini menu help punya orang lain, ketik `/help` sendiri ya."), ephemeral=True)
        await interaction.response.edit_message(embed=help_embed(self.values[0], self.prefix, self.lang), view=self.view)

class HelpView(discord.ui.View):
    def __init__(self, owner_id, prefix, lang="id"):
        super().__init__(timeout=180)
        self.add_item(HelpSelect(owner_id, prefix, lang))

@tree.command(name="help", description="Lihat semua command bot")
async def help_cmd(interaction: discord.Interaction):
    prefix = load_json(PREFIX_FILE, {}).get(str(interaction.user.id)) or get_guild_config(interaction.guild_id).get("prefix", "md!")
    await interaction.response.send_message(embed=help_embed("home", prefix, get_user_lang(interaction.user.id)), view=HelpView(interaction.user.id, prefix, get_user_lang(interaction.user.id)))

@tree.command(name="userinfo", description="Lihat info member")
async def userinfo(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    embed = make_embed(f"👤 Info - {member.display_name}")
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="Username", value=member.name, inline=True)
    embed.add_field(name="ID", value=member.id, inline=True)
    embed.add_field(name="Join Server", value=member.joined_at.strftime("%d %b %Y") if member.joined_at else "-", inline=True)
    embed.add_field(name="Role", value=", ".join(r.mention for r in member.roles[1:]) or "Tidak ada", inline=False)
    await interaction.response.send_message(embed=embed)

@tree.command(name="serverinfo", description="Lihat info server ini")
async def serverinfo(interaction: discord.Interaction):
    g = interaction.guild
    embed = make_embed(f"🌙 {g.name}", color=0x2ecc71)
    if g.icon:
        embed.set_thumbnail(url=g.icon.url)
    embed.add_field(name="👑 Owner", value=f"<@{g.owner_id}>", inline=True)
    embed.add_field(name="👥 Member", value=f"{g.member_count} orang", inline=True)
    embed.add_field(name="📅 Dibuat", value=g.created_at.strftime("%d %b %Y"), inline=True)
    await interaction.response.send_message(embed=embed)

@tree.command(name="lapor", description="Lapor member yang melanggar")
async def lapor(interaction: discord.Interaction, target: discord.Member, alasan: str, bukti: str = "Tidak ada"):
    cfg = get_guild_config(interaction.guild_id)
    embed = make_embed("🚨 LAPORAN BARU", color=0xe74c3c)
    embed.add_field(name="🎯 Dilaporkan", value=target.mention, inline=False)
    embed.add_field(name="👤 Pelapor", value=interaction.user.mention, inline=False)
    embed.add_field(name="📝 Alasan", value=alasan, inline=False)
    embed.add_field(name="📸 Bukti", value=bukti, inline=False)
    channel_id = cfg.get("laporan_channel") or cfg.get("whitelist_channel")
    channel = bot.get_channel(int(channel_id)) if channel_id else None
    if channel:
        await channel.send(content=f"<@&{cfg['staff_role']}> Ada laporan baru!" if cfg.get("staff_role") else "", embed=embed)
    await interaction.response.send_message("✅ Laporan udah terkirim ke Staff!", ephemeral=True)

# ===== MODERASI =====
@tree.command(name="mute", description="Mute member (Staff Only)")
async def mute(interaction: discord.Interaction, member: discord.Member, menit: int = 10, alasan: str = "Melanggar rules"):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    try:
        await member.timeout(datetime.timedelta(minutes=max(1, min(menit, 40320))), reason=alasan)
        await interaction.response.send_message(f"🔇 {member.mention} di-mute {menit} menit. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal mute! {e}", ephemeral=True)

@tree.command(name="kick", description="Kick member (Staff Only)")
async def kick(interaction: discord.Interaction, member: discord.Member, alasan: str = "Melanggar rules"):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    try:
        await member.kick(reason=alasan)
        await interaction.response.send_message(f"👢 {member.mention} di-kick. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal kick! {e}", ephemeral=True)

@tree.command(name="ban", description="Ban member (Staff Only)")
async def ban(interaction: discord.Interaction, member: discord.Member, alasan: str = "Melanggar rules berat"):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    try:
        await member.ban(reason=alasan)
        await interaction.response.send_message(f"🔨 {member.mention} di-BAN. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal ban! {e}", ephemeral=True)

@tree.command(name="clear", description="Hapus chat (Staff Only)")
async def clear(interaction: discord.Interaction, jumlah: int = 10):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=max(1, min(jumlah, 100)))
    await interaction.followup.send(f"🧹 Berhasil hapus {len(deleted)} pesan!", ephemeral=True)


@tree.command(name="timeout", description="Timeout member (Staff Only)")
async def timeout_cmd(interaction: discord.Interaction, member: discord.Member, menit: int = 10, alasan: str = "Melanggar rules"):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    try:
        await member.timeout(datetime.timedelta(minutes=max(1, min(menit, 40320))), reason=alasan)
        await interaction.response.send_message(f"🔇 {member.mention} di-timeout {menit} menit. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal timeout! {e}", ephemeral=True)

@tree.command(name="untimeout", description="Cabut timeout member (Staff Only)")
async def untimeout_cmd(interaction: discord.Interaction, member: discord.Member):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    try:
        await member.timeout(None)
        await interaction.response.send_message(f"🔊 Timeout {member.mention} dicabut!")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal untimeout! {e}", ephemeral=True)

@tree.command(name="unban", description="Unban user pakai ID (Staff Only)")
async def unban_cmd(interaction: discord.Interaction, user_id: str, alasan: str = "Dimaafkan"):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    try:
        await interaction.guild.unban(discord.Object(id=int(user_id)), reason=alasan)
        await interaction.response.send_message(f"✅ User `{user_id}` di-unban. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal unban! {e}", ephemeral=True)

@tree.command(name="purge", description="Hapus chat (Staff Only)")
async def purge_cmd(interaction: discord.Interaction, jumlah: int = 10):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=max(1, min(jumlah, 100)))
    await interaction.followup.send(f"🧹 Berhasil hapus {len(deleted)} pesan!", ephemeral=True)


async def kirim_log(guild, teks):
    cfg = get_guild_config(guild.id)
    if cfg.get("log_channel"):
        ch = guild.get_channel(int(cfg["log_channel"]))
        if ch:
            try: await ch.send(teks)
            except: pass

@tree.command(name="warn", description="Kasih peringatan ke member (Staff Only)")
async def warn_cmd(interaction: discord.Interaction, member: discord.Member, alasan: str = "Melanggar rules"):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    data = load_json(WARN_FILE, {})
    daftar = data.setdefault(str(interaction.guild_id), {}).setdefault(str(member.id), [])
    daftar.append({"alasan": alasan, "oleh": str(interaction.user.id), "waktu": datetime.datetime.now().strftime("%d/%m/%Y %H:%M")})
    save_json(WARN_FILE, data)
    await interaction.response.send_message(f"⚠️ {member.mention} kena warn ke-{len(daftar)}. Alasan: {alasan}")
    await kirim_log(interaction.guild, f"⚠️ **WARN** {member.mention} oleh {interaction.user.mention} (total {len(daftar)}x). Alasan: {alasan}")
    try: await member.send(f"⚠️ Kamu kena warn di **{interaction.guild.name}**. Alasan: {alasan} (total warn: {len(daftar)})")
    except: pass

@tree.command(name="warnings", description="Lihat warn member (Staff Only)")
async def warnings_cmd(interaction: discord.Interaction, member: discord.Member):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    daftar = load_json(WARN_FILE, {}).get(str(interaction.guild_id), {}).get(str(member.id), [])
    if not daftar:
        return await interaction.response.send_message(f"✅ {member.mention} bersih, nggak punya warn.", ephemeral=True)
    isi = "\n".join(f"{i+1}. {w['alasan']} — oleh <@{w['oleh']}> ({w['waktu']})" for i, w in enumerate(daftar))
    await interaction.response.send_message(embed=make_embed(f"⚠️ Warn {member.display_name} ({len(daftar)}x)", isi, 0xf39c12), ephemeral=True)

@tree.command(name="clearwarnings", description="Hapus semua warn member (Staff Only)")
async def clearwarnings_cmd(interaction: discord.Interaction, member: discord.Member):
    if not is_staff(interaction):
        return await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
    data = load_json(WARN_FILE, {})
    jumlah = len(data.get(str(interaction.guild_id), {}).pop(str(member.id), []))
    save_json(WARN_FILE, data)
    await interaction.response.send_message(f"🧹 {jumlah} warn {member.mention} dihapus!")
    await kirim_log(interaction.guild, f"🧹 **CLEARWARN** {member.mention} oleh {interaction.user.mention} ({jumlah} warn dihapus)")

def simpan_channel(guild_id, key, channel):
    data = load_config(); cfg = data.setdefault(str(guild_id), {})
    cfg[key] = str(channel.id); save_config(data)

@tree.command(name="setlog", description="Atur channel log (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
async def setlog_cmd(interaction: discord.Interaction, channel: discord.TextChannel):
    simpan_channel(interaction.guild_id, "log_channel", channel)
    await interaction.response.send_message(f"✅ Channel log diatur ke {channel.mention}")

@tree.command(name="setwelcome", description="Atur channel welcome (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
async def setwelcome_cmd(interaction: discord.Interaction, channel: discord.TextChannel):
    simpan_channel(interaction.guild_id, "welcome_channel", channel)
    await interaction.response.send_message(f"✅ Channel welcome diatur ke {channel.mention}")

@tree.command(name="setlevelchannel", description="Atur channel pengumuman level (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
async def setlevelchannel_cmd(interaction: discord.Interaction, channel: discord.TextChannel):
    simpan_channel(interaction.guild_id, "level_channel", channel)
    await interaction.response.send_message(f"✅ Channel level diatur ke {channel.mention}")


_spam = {}
async def cek_automod(message):
    cfg = get_guild_config(message.guild.id).get("automod") or {}
    if not cfg.get("aktif"):
        return False
    if message.author.guild_permissions.administrator or message.author.guild_permissions.manage_messages:
        return False
    isi = message.content or ""
    alasan = None
    if cfg.get("link") and re.search(r"(https?://|discord\.gg/|discord\.com/invite/)", isi, re.I):
        alasan = "link"
    elif cfg.get("caps") and len(isi) > 10 and sum(c.isupper() for c in isi) > 0.8 * max(1, sum(c.isalpha() for c in isi)):
        alasan = "caps"
    elif len(message.mentions) > 5:
        alasan = "mention spam"
    elif any(re.search(r"\b" + re.escape(k) + r"\b", isi, re.I) for k in cfg.get("kata", [])):
        alasan = "kata terlarang"
    elif cfg.get("spam"):
        sekarang = datetime.datetime.now().timestamp()
        riwayat = [t for t in _spam.get(message.author.id, []) if sekarang - t < 5]
        riwayat.append(sekarang); _spam[message.author.id] = riwayat
        if len(riwayat) >= 5:
            alasan = "spam"; _spam[message.author.id] = []
    if not alasan:
        return False
    try: await message.delete()
    except: pass
    try: await message.channel.send(f"🛡️ {message.author.mention} pesanmu dihapus AutoMod ({alasan}).", delete_after=5)
    except: pass
    await kirim_log(message.guild, f"🛡️ **AUTOMOD** {message.author.mention} di {message.channel.mention} ({alasan}): {isi[:200]}")
    return True

@tree.command(name="automod", description="Atur AutoMod server (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.choices(pilihan=[app_commands.Choice(name=p, value=p) for p in ["on", "off", "status", "link", "caps", "spam", "kata", "katareset"]])
async def automod_cmd(interaction: discord.Interaction, pilihan: str, kata: str = ""):
    data = load_config(); cfg = data.setdefault(str(interaction.guild_id), {})
    am = cfg.setdefault("automod", {"aktif": False, "link": True, "caps": False, "spam": True, "kata": []})
    if pilihan == "on": am["aktif"] = True; teks = "🛡️ AutoMod **ON**"
    elif pilihan == "off": am["aktif"] = False; teks = "🛡️ AutoMod **OFF**"
    elif pilihan in ("link", "caps", "spam"):
        am[pilihan] = not am.get(pilihan); teks = f"🛡️ Filter {pilihan}: **{'ON' if am[pilihan] else 'OFF'}**"
    elif pilihan == "kata":
        if not kata: return await interaction.response.send_message("Isi parameter `kata` dulu ya.", ephemeral=True)
        if kata.lower() not in am["kata"]: am["kata"].append(kata.lower())
        teks = f"🛡️ Kata terlarang ditambahin. Total: {len(am['kata'])}"
    elif pilihan == "katareset": am["kata"] = []; teks = "🛡️ Daftar kata terlarang dikosongin."
    else:
        teks = (f"🛡️ **AutoMod:** {'ON' if am.get('aktif') else 'OFF'}\n"
                f"Link: {'ON' if am.get('link') else 'OFF'} | Caps: {'ON' if am.get('caps') else 'OFF'} | Spam: {'ON' if am.get('spam') else 'OFF'}\n"
                f"Kata terlarang: {len(am.get('kata', []))}")
    save_config(data)
    await interaction.response.send_message(teks)

# ===== GAME TEBAK-TEBAKAN TENSURA =====
from soal_tebak import SOAL
QUIZ_FILE = os.path.join(DATA_DIR, "quiz.json")
quiz_aktif = set()

def quiz_skor(guild_id, user_id, tambah=0):
    data = load_json(QUIZ_FILE, {})
    gid, uid = str(guild_id), str(user_id)
    data.setdefault(gid, {})
    data[gid][uid] = data[gid].get(uid, 0) + tambah
    if tambah:
        save_json(QUIZ_FILE, data)
    return data[gid][uid]

class TebakView(discord.ui.View):
    def __init__(self, jawaban):
        super().__init__(timeout=20)
        self.jawaban = jawaban
        self.selesai = False
    async def jawab(self, interaction, pilihan):
        if self.selesai:
            return await interaction.response.send_message("⏰ Udah ada yang jawab duluan!", ephemeral=True)
        if pilihan != self.jawaban:
            return await interaction.response.send_message("❌ Salah! Coba lagi, masih ada waktu.", ephemeral=True)
        self.selesai = True
        for item in self.children:
            item.disabled = True
            if item.label == self.jawaban:
                item.style = discord.ButtonStyle.success
        skor = quiz_skor(interaction.guild_id, interaction.user.id, 10)
        await interaction.response.edit_message(
            embed=make_embed("🎉 Bener!", f"{interaction.user.mention} jawab **{self.jawaban}**\n+**10 poin**, total skor: **{skor}** 🏆"),
            view=self)
        self.stop()

def buat_tombol(view, label):
    tombol = discord.ui.Button(label=label, style=discord.ButtonStyle.primary)
    async def callback(interaction):
        await view.jawab(interaction, label)
    tombol.callback = callback
    return tombol

@tree.command(name="tebak", description="Kuis tebak-tebakan Tensura")
async def tebak(interaction: discord.Interaction):
    if interaction.channel_id in quiz_aktif:
        return await interaction.response.send_message("⏳ Masih ada kuis jalan di channel ini!", ephemeral=True)
    kategori, tanya, jawaban, salah = random.choice(SOAL)
    quiz_aktif.add(interaction.channel_id)
    try:
        if random.random() < 0.5:
            pilihan = salah + [jawaban]
            random.shuffle(pilihan)
            view = TebakView(jawaban)
            for p in pilihan:
                view.add_item(buat_tombol(view, p))
            await interaction.response.send_message(
                embed=make_embed(f"🧠 Tebak {kategori}!", f"{tanya}\n\n⏰ 20 detik, yang bener duluan dapet 10 poin!"), view=view)
            await view.wait()
            if not view.selesai:
                for item in view.children:
                    item.disabled = True
                await interaction.edit_original_response(
                    embed=make_embed("⏰ Waktu habis!", f"Jawabannya: **{jawaban}**"), view=view)
        else:
            await interaction.response.send_message(
                embed=make_embed(f"🧠 Tebak {kategori}! (ketik jawaban)", f"{tanya}\n\n✍️ Ketik jawabanmu di chat, 20 detik!"))
            def cek(m):
                return m.channel.id == interaction.channel_id and not m.author.bot
            akhir = time.time() + 20
            while time.time() < akhir:
                try:
                    m = await bot.wait_for("message", check=cek, timeout=akhir - time.time())
                except asyncio.TimeoutError:
                    break
                if m.content.strip().lower() == jawaban.lower():
                    skor = quiz_skor(interaction.guild_id, m.author.id, 10)
                    return await interaction.followup.send(
                        embed=make_embed("🎉 Bener!", f"{m.author.mention} jawab **{jawaban}**\n+**10 poin**, total skor: **{skor}** 🏆"))
                await m.add_reaction("❌")
            await interaction.followup.send(embed=make_embed("⏰ Waktu habis!", f"Jawabannya: **{jawaban}**"))
    finally:
        quiz_aktif.discard(interaction.channel_id)

@tree.command(name="tebaktop", description="Leaderboard kuis tebak-tebakan")
async def tebaktop(interaction: discord.Interaction):
    data = load_json(QUIZ_FILE, {}).get(str(interaction.guild_id), {})
    if not data:
        return await interaction.response.send_message("Belum ada yang main. Mulai pakai `/tebak`!", ephemeral=True)
    urutan = sorted(data.items(), key=lambda x: x[1], reverse=True)[:10]
    medali = ["🥇", "🥈", "🥉"]
    lines = [f"{medali[i] if i < 3 else f'**#{i+1}**'} <@{uid}> - **{skor} poin**" for i, (uid, skor) in enumerate(urutan)]
    await interaction.response.send_message(embed=make_embed("🏆 Leaderboard Tebak-Tebakan", "\n".join(lines)))

# ===== MUSIK =====
YTDL_OPTS = {"format": "bestaudio/best", "quiet": True, "no_warnings": True, "default_search": "ytsearch", "noplaylist": True, "source_address": "0.0.0.0"}
music_queues = {}
music_now = {}
music_loop = {}
music_volume = {}
music_started = {}
music_paused_at = {}
music_restart = {}
music_channels = {}

def format_durasi(detik):
    if not detik:
        return "?:??"
    menit, detik = divmod(int(detik), 60)
    jam, menit = divmod(menit, 60)
    return f"{jam}:{menit:02d}:{detik:02d}" if jam else f"{menit}:{detik:02d}"

def loop_text(guild_id):
    loop = music_loop.get(guild_id, 0)
    if loop == "queue":
        return "\n🔁 Loop antrian: ON"
    if loop == -1:
        return "\n🔁 Loop lagu: tanpa batas"
    if isinstance(loop, int) and loop > 0:
        return f"\n🔁 Loop lagu: sisa {loop}x"
    return ""

async def cari_lagu(query):
    loop = asyncio.get_running_loop()
    def extract(q):
        with yt_dlp.YoutubeDL(YTDL_OPTS) as ydl:
            info = ydl.extract_info(q, download=False)
            if "entries" in info:
                entries = [e for e in info["entries"] if e]
                if not entries:
                    raise Exception("Nggak ketemu")
                info = entries[0]
            return {"title": info.get("title", "Unknown"), "url": info["url"], "webpage": info.get("webpage_url", ""), "duration": info.get("duration"), "thumbnail": info.get("thumbnail"), "headers": info.get("http_headers", {})}
    if query.startswith("http"):
        return await loop.run_in_executor(None, extract, query)
    try:
        return await loop.run_in_executor(None, extract, f"scsearch1:{query}")
    except Exception as e:
        print(f"SoundCloud gagal, coba YouTube: {e}")
        return await loop.run_in_executor(None, extract, query)

def play_next(guild, announce=False):
    bot.loop.create_task(_play_next(guild, announce))

async def _play_next(guild, announce=False):
    queue = music_queues.get(guild.id, [])
    vc = guild.voice_client
    if not vc or not vc.is_connected():
        return
    seek = 0
    if guild.id in music_restart:
        lagu, seek = music_restart.pop(guild.id)
        music_now[guild.id] = lagu
    elif isinstance(music_loop.get(guild.id), int) and music_loop[guild.id] != 0 and music_now.get(guild.id):
        if music_loop[guild.id] > 0:
            music_loop[guild.id] -= 1
        lagu = music_now[guild.id]
    elif music_loop.get(guild.id) == "queue" and music_now.get(guild.id):
        queue.append(music_now[guild.id])
        lagu = queue.pop(0)
        music_now[guild.id] = lagu
    elif queue:
        lagu = queue.pop(0)
        music_now[guild.id] = lagu
    else:
        music_now.pop(guild.id, None)
        if announce and music_channels.get(guild.id):
            try:
                await music_channels[guild.id].send(embed=make_embed("✅ Antrian Selesai", "Semua lagu udah diputar. Pakai `/play` buat nambah lagi 🌙"))
            except:
                pass
        return
    if lagu.get("webpage"):
        try:
            fresh = await cari_lagu(lagu["webpage"])
            lagu["url"] = fresh["url"]
            lagu["headers"] = fresh.get("headers", {})
        except Exception as e:
            print(f"Refresh link gagal, pakai link lama: {e}")
    if not vc.is_connected() or vc.is_playing():
        return
    vol = music_volume.get(guild.id, 0.5)
    opts = {"before_options": "", "options": f"-vn -ar 48000 -ac 2 -filter:a volume={vol}"}
    if seek > 1:
        opts["before_options"] += f"-ss {int(seek)} "
    headers = lagu.get("headers") or {}
    if headers:
        header_str = "".join(f"{k}: {v}\r\n" for k, v in headers.items())
        opts["before_options"] += f'-headers "{header_str}"'
    try:
        source = discord.FFmpegOpusAudio(lagu["url"], executable=FFMPEG_EXE, bitrate=128, **opts)
    except Exception as e:
        print(f"FFmpeg error: {e}")
        music_loop[guild.id] = 0
        play_next(guild, announce=announce)
        return
    music_started[guild.id] = time.time() - seek
    music_paused_at.pop(guild.id, None)
    def after_play(error):
        if error:
            print(f"Music error: {error}")
        play_next(guild, announce=True)
    vc.play(source, after=after_play)
    if announce and seek == 0 and music_channels.get(guild.id):
        embed = make_embed("⏭️ Lagu Berikutnya", f"**[{lagu['title']}]({lagu['webpage']})**\n⏱️ {format_durasi(lagu['duration'])} • Request: {lagu.get('requester', '-')}" + loop_text(guild.id))
        if lagu.get("thumbnail"):
            embed.set_thumbnail(url=lagu["thumbnail"])
        try:
            await music_channels[guild.id].send(embed=embed)
        except:
            pass

async def join_voice(interaction):
    if not interaction.user.voice or not interaction.user.voice.channel:
        await interaction.followup.send("❌ Masuk voice channel dulu!", ephemeral=True)
        return None
    channel = interaction.user.voice.channel
    vc = interaction.guild.voice_client
    if vc:
        if vc.channel != channel:
            await vc.move_to(channel)
        return vc
    return await channel.connect()

@tree.command(name="play", description="Putar lagu (judul / link YouTube / SoundCloud)")
@app_commands.describe(query="Judul lagu atau link")
async def play(interaction: discord.Interaction, query: str):
    if yt_dlp is None:
        return await interaction.response.send_message("❌ Library `yt-dlp` belum keinstall. Tambahin ke requirements.txt dulu.", ephemeral=True)
    await interaction.response.defer()
    vc = await join_voice(interaction)
    if not vc:
        return
    try:
        lagu = await cari_lagu(query)
    except Exception as e:
        print(f"Play error: {e}")
        return await interaction.followup.send("❌ Lagunya nggak ketemu di SoundCloud maupun YouTube. Coba judul + nama penyanyinya.", ephemeral=True)
    lagu["requester"] = interaction.user.display_name
    music_channels[interaction.guild_id] = interaction.channel
    music_queues.setdefault(interaction.guild_id, []).append(lagu)
    if vc.is_playing() or vc.is_paused():
        posisi = len(music_queues[interaction.guild_id])
        embed = make_embed("🎵 Masuk Antrian", f"**[{lagu['title']}]({lagu['webpage']})**\n⏱️ {format_durasi(lagu['duration'])} • Posisi **#{posisi}**")
    else:
        play_next(interaction.guild)
        embed = make_embed("▶️ Sekarang Memutar", f"**[{lagu['title']}]({lagu['webpage']})**\n⏱️ {format_durasi(lagu['duration'])} • Request: {lagu['requester']}")
    if lagu.get("thumbnail"):
        embed.set_thumbnail(url=lagu["thumbnail"])
    await interaction.followup.send(embed=embed)

@tree.command(name="skip", description="Lewati lagu yang lagi main")
async def skip(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if not vc or not vc.is_playing():
        return await interaction.response.send_message("❌ Nggak ada lagu yang main.", ephemeral=True)
    vc.stop()
    await interaction.response.send_message("⏭️ Lagu dilewati!")

@tree.command(name="pause", description="Pause lagu")
async def pause(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if not vc or not vc.is_playing():
        return await interaction.response.send_message("❌ Nggak ada lagu yang main.", ephemeral=True)
    vc.pause()
    music_paused_at[interaction.guild_id] = time.time()
    await interaction.response.send_message("⏸️ Di-pause.")

@tree.command(name="resume", description="Lanjutin lagu yang di-pause")
async def resume(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if not vc or not vc.is_paused():
        return await interaction.response.send_message("❌ Nggak ada lagu yang lagi di-pause.", ephemeral=True)
    vc.resume()
    paused_at = music_paused_at.pop(interaction.guild_id, None)
    if paused_at and interaction.guild_id in music_started:
        music_started[interaction.guild_id] += time.time() - paused_at
    await interaction.response.send_message("▶️ Dilanjutin!")

@tree.command(name="stop", description="Stop musik & bot keluar voice")
async def stop(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if not vc:
        return await interaction.response.send_message("❌ Bot nggak di voice.", ephemeral=True)
    music_queues[interaction.guild_id] = []
    music_now.pop(interaction.guild_id, None)
    music_loop[interaction.guild_id] = 0
    music_restart.pop(interaction.guild_id, None)
    await vc.disconnect()
    await interaction.response.send_message("⏹️ Musik berhenti, bot keluar voice.")

@tree.command(name="queue", description="Lihat antrian lagu")
async def queue_cmd(interaction: discord.Interaction):
    now = music_now.get(interaction.guild_id)
    queue = music_queues.get(interaction.guild_id, [])
    if not now and not queue:
        return await interaction.response.send_message("❌ Antrian kosong. Pakai `/play` dulu!", ephemeral=True)
    lines = []
    if now:
        lines.append(f"▶️ **Sekarang:** {now['title']} ({format_durasi(now['duration'])})" + loop_text(interaction.guild_id))
    for i, lagu in enumerate(queue[:10], 1):
        lines.append(f"**{i}.** {lagu['title']} ({format_durasi(lagu['duration'])})")
    if len(queue) > 10:
        lines.append(f"...dan {len(queue) - 10} lagu lagi")
    await interaction.response.send_message(embed=make_embed("🎵 Antrian Lagu", "\n".join(lines)))

@tree.command(name="nowplaying", description="Lihat lagu yang lagi main")
async def nowplaying(interaction: discord.Interaction):
    now = music_now.get(interaction.guild_id)
    if not now:
        return await interaction.response.send_message("❌ Nggak ada lagu yang main.", ephemeral=True)
    embed = make_embed("▶️ Sekarang Memutar", f"**[{now['title']}]({now['webpage']})**\n⏱️ {format_durasi(now['duration'])} • Request: {now.get('requester', '-')}" + loop_text(interaction.guild_id))
    if now.get("thumbnail"):
        embed.set_thumbnail(url=now["thumbnail"])
    await interaction.response.send_message(embed=embed)

@tree.command(name="loop", description="Loop lagu / antrian")
@app_commands.describe(mode="off / lagu / antrian", jumlah="Berapa kali diulang (0 = tanpa batas, khusus mode lagu)")
@app_commands.choices(mode=[
    app_commands.Choice(name="off - matikan loop", value="off"),
    app_commands.Choice(name="lagu - ulang lagu ini", value="lagu"),
    app_commands.Choice(name="antrian - ulang satu antrian", value="antrian"),
])
async def loop_cmd(interaction: discord.Interaction, mode: app_commands.Choice[str], jumlah: int = 0):
    if mode.value == "off":
        music_loop[interaction.guild_id] = 0
        await interaction.response.send_message("🔁 Loop: **OFF**")
    elif mode.value == "antrian":
        music_loop[interaction.guild_id] = "queue"
        await interaction.response.send_message("🔁 Loop antrian: **ON**")
    else:
        jumlah = max(0, min(jumlah, 100))
        music_loop[interaction.guild_id] = jumlah if jumlah > 0 else -1
        await interaction.response.send_message(f"🔁 Loop lagu: **{jumlah}x**" if jumlah else "🔁 Loop lagu: **tanpa batas**")

@tree.command(name="shuffle", description="Acak antrian lagu")
async def shuffle_cmd(interaction: discord.Interaction):
    queue = music_queues.get(interaction.guild_id, [])
    if len(queue) < 2:
        return await interaction.response.send_message("❌ Antrian kurang dari 2 lagu.", ephemeral=True)
    random.shuffle(queue)
    await interaction.response.send_message("🔀 Antrian diacak!")

@tree.command(name="volume", description="Atur volume 1-100")
@app_commands.describe(persen="Volume 1 sampai 100")
async def volume_cmd(interaction: discord.Interaction, persen: int):
    persen = max(1, min(persen, 100))
    music_volume[interaction.guild_id] = persen / 100
    vc = interaction.guild.voice_client
    now = music_now.get(interaction.guild_id)
    if vc and now and (vc.is_playing() or vc.is_paused()):
        elapsed = time.time() - music_started.get(interaction.guild_id, time.time())
        if interaction.guild_id in music_paused_at:
            elapsed -= time.time() - music_paused_at[interaction.guild_id]
        music_restart[interaction.guild_id] = (now, max(0, elapsed))
        vc.stop()
        await interaction.response.send_message(f"🔊 Volume: **{persen}%**")
    else:
        await interaction.response.send_message(f"🔊 Volume: **{persen}%** (berlaku di lagu berikutnya)")

# ===== PREFIX MUSIK =====
@tree.command(name="setprefix", description="Ganti prefix command musik server (Admin Only)")
@app_commands.describe(prefix="Prefix baru, contoh: md! atau . atau !")
@app_commands.checks.has_permissions(administrator=True)
async def setprefix(interaction: discord.Interaction, prefix: str):
    if len(prefix) > 5 or " " in prefix:
        return await interaction.response.send_message("❌ Prefix maksimal 5 karakter dan nggak boleh ada spasi.", ephemeral=True)
    data = load_config(); data.setdefault(str(interaction.guild_id), {})["prefix"] = prefix; save_config(data)
    await interaction.response.send_message(f"✅ Prefix server diganti jadi `{prefix}`. Contoh: `{prefix}p judul lagu`")

@tree.command(name="myprefix", description="Atur prefix musik kamu sendiri")
@app_commands.describe(prefix="Prefix kamu, contoh: za! atau . (kosongin buat lihat, ketik reset buat hapus)")
async def myprefix(interaction: discord.Interaction, prefix: str = None):
    data = load_json(PREFIX_FILE, {})
    uid = str(interaction.user.id)
    if prefix is None:
        sekarang = data.get(uid)
        if sekarang:
            return await interaction.response.send_message(f"🎵 Prefix kamu: `{sekarang}`. Contoh: `{sekarang}p judul lagu`", ephemeral=True)
        return await interaction.response.send_message("🎵 Kamu belum punya prefix sendiri, masih pakai `md!`. Atur pakai `/myprefix za!`", ephemeral=True)
    if prefix.lower() == "reset":
        data.pop(uid, None); save_json(PREFIX_FILE, data)
        return await interaction.response.send_message("✅ Prefix kamu dihapus, balik pakai `md!`.", ephemeral=True)
    if len(prefix) > 5 or " " in prefix or prefix.startswith("/"):
        return await interaction.response.send_message("❌ Prefix maksimal 5 karakter, nggak boleh ada spasi, dan nggak boleh diawali `/`.", ephemeral=True)
    data[uid] = prefix; save_json(PREFIX_FILE, data)
    await interaction.response.send_message(f"✅ Prefix kamu sekarang `{prefix}`. Coba ketik `{prefix}p judul lagu` 🎵", ephemeral=True)

async def join_voice_ctx(ctx):
    if not ctx.author.voice or not ctx.author.voice.channel:
        await ctx.send("❌ Masuk voice channel dulu!")
        return None
    channel = ctx.author.voice.channel
    vc = ctx.guild.voice_client
    if vc:
        if vc.channel != channel:
            await vc.move_to(channel)
        return vc
    return await channel.connect()


music_stay = {}

@bot.tree.command(name="stay", description="Bot stay di voice sampai disuruh keluar")
@app_commands.describe(channel="Voice channel yang dimasuki (kosongkan = channel kamu)")
async def stay_cmd(interaction: discord.Interaction, channel: discord.VoiceChannel = None):
    target = channel or (interaction.user.voice.channel if interaction.user.voice else None)
    if not target:
        return await interaction.response.send_message("❌ Pilih voice channel, atau masuk voice dulu.", ephemeral=True)
    vc = interaction.guild.voice_client
    if music_stay.get(interaction.guild.id) and vc and vc.channel == target:
        music_stay[interaction.guild.id] = False
        return await interaction.response.send_message("📌 Mode stay **OFF**. Bot tetap di voice, pakai `/stop` buat keluarin.", ephemeral=True)
    if not vc:
        await target.connect()
    elif vc.channel != target:
        await vc.move_to(target)
    music_stay[interaction.guild.id] = True
    await interaction.response.send_message(f"📌 Mode stay **ON** di {target.mention}. Bot tetap di sana sampai `/stop` atau di-disconnect.", ephemeral=True)

@bot.command(name="play", aliases=["p"])
async def play_prefix(ctx, *, query: str = None):
    if not query:
        return await ctx.send("❌ Contoh: `md!p judul lagu`")
    if yt_dlp is None:
        return await ctx.send("❌ Library `yt-dlp` belum keinstall.")
    vc = await join_voice_ctx(ctx)
    if not vc:
        return
    async with ctx.typing():
        try:
            lagu = await cari_lagu(query)
        except Exception as e:
            print(f"Play error: {e}")
            return await ctx.send("❌ Lagunya nggak ketemu. Coba judul + nama penyanyinya.")
    lagu["requester"] = ctx.author.display_name
    music_channels[ctx.guild.id] = ctx.channel
    music_queues.setdefault(ctx.guild.id, []).append(lagu)
    if vc.is_playing() or vc.is_paused():
        posisi = len(music_queues[ctx.guild.id])
        embed = make_embed("🎵 Masuk Antrian", f"**[{lagu['title']}]({lagu['webpage']})**\n⏱️ {format_durasi(lagu['duration'])} • Posisi **#{posisi}**")
    else:
        play_next(ctx.guild)
        embed = make_embed("▶️ Sekarang Memutar", f"**[{lagu['title']}]({lagu['webpage']})**\n⏱️ {format_durasi(lagu['duration'])} • Request: {lagu['requester']}")
    if lagu.get("thumbnail"):
        embed.set_thumbnail(url=lagu["thumbnail"])
    await ctx.send(embed=embed)

@bot.command(name="skip", aliases=["s"])
async def skip_prefix(ctx):
    vc = ctx.guild.voice_client
    if not vc or not vc.is_playing():
        return await ctx.send("❌ Nggak ada lagu yang main.")
    vc.stop(); await ctx.send("⏭️ Lagu dilewati!")

@bot.command(name="pause", aliases=["pa"])
async def pause_prefix(ctx):
    vc = ctx.guild.voice_client
    if not vc or not vc.is_playing():
        return await ctx.send("❌ Nggak ada lagu yang main.")
    vc.pause(); music_paused_at[ctx.guild.id] = time.time(); await ctx.send("⏸️ Di-pause.")

@bot.command(name="resume", aliases=["r"])
async def resume_prefix(ctx):
    vc = ctx.guild.voice_client
    if not vc or not vc.is_paused():
        return await ctx.send("❌ Nggak ada lagu yang lagi di-pause.")
    vc.resume()
    paused_at = music_paused_at.pop(ctx.guild.id, None)
    if paused_at and ctx.guild.id in music_started:
        music_started[ctx.guild.id] += time.time() - paused_at
    await ctx.send("▶️ Dilanjutin!")

@bot.command(name="stop", aliases=["st"])
async def stop_prefix(ctx):
    vc = ctx.guild.voice_client
    if not vc:
        return await ctx.send("❌ Bot nggak di voice.")
    music_queues[ctx.guild.id] = []; music_stay[ctx.guild.id] = False; music_now.pop(ctx.guild.id, None)
    music_loop[ctx.guild.id] = 0; music_restart.pop(ctx.guild.id, None)
    await vc.disconnect(); await ctx.send("⏹️ Musik berhenti, bot keluar voice.")

@bot.command(name="queue", aliases=["q"])
async def queue_prefix(ctx):
    now = music_now.get(ctx.guild.id); queue = music_queues.get(ctx.guild.id, [])
    if not now and not queue:
        return await ctx.send("❌ Antrian kosong.")
    lines = [f"▶️ **Sekarang:** {now['title']} ({format_durasi(now['duration'])})" + loop_text(ctx.guild.id)] if now else []
    lines += [f"**{i}.** {lagu['title']} ({format_durasi(lagu['duration'])})" for i, lagu in enumerate(queue[:10], 1)]
    if len(queue) > 10:
        lines.append(f"...dan {len(queue) - 10} lagu lagi")
    await ctx.send(embed=make_embed("🎵 Antrian Lagu", "\n".join(lines)))

@bot.command(name="nowplaying", aliases=["np"])
async def np_prefix(ctx):
    now = music_now.get(ctx.guild.id)
    if not now:
        return await ctx.send("❌ Nggak ada lagu yang main.")
    embed = make_embed("▶️ Sekarang Memutar", f"**[{now['title']}]({now['webpage']})**\n⏱️ {format_durasi(now['duration'])} • Request: {now.get('requester', '-')}" + loop_text(ctx.guild.id))
    if now.get("thumbnail"):
        embed.set_thumbnail(url=now["thumbnail"])
    await ctx.send(embed=embed)

@bot.command(name="loop", aliases=["l"])
async def loop_prefix(ctx, arg: str = None):
    if arg is None:
        teks = loop_text(ctx.guild.id).strip()
        return await ctx.send(teks if teks else "🔁 Loop: **OFF**. Contoh: `md!l 3`, `md!l queue`, `md!l off`")
    arg = arg.lower()
    if arg in ("off", "0"):
        music_loop[ctx.guild.id] = 0
        await ctx.send("🔁 Loop: **OFF**")
    elif arg in ("queue", "antrian", "q"):
        music_loop[ctx.guild.id] = "queue"
        await ctx.send("🔁 Loop antrian: **ON**")
    elif arg.isdigit():
        jumlah = max(1, min(int(arg), 100))
        music_loop[ctx.guild.id] = jumlah
        await ctx.send(f"🔁 Loop lagu: **{jumlah}x**")
    else:
        await ctx.send("❌ Contoh: `md!l 3`, `md!l queue`, `md!l off`")

@bot.command(name="shuffle", aliases=["sh"])
async def shuffle_prefix(ctx):
    queue = music_queues.get(ctx.guild.id, [])
    if len(queue) < 2:
        return await ctx.send("❌ Antrian kurang dari 2 lagu.")
    random.shuffle(queue); await ctx.send("🔀 Antrian diacak!")

@bot.command(name="volume", aliases=["v", "vol"])
async def volume_prefix(ctx, persen: int = None):
    if persen is None:
        return await ctx.send(f"🔊 Volume sekarang: **{int(music_volume.get(ctx.guild.id, 0.5) * 100)}%**")
    persen = max(1, min(persen, 100))
    music_volume[ctx.guild.id] = persen / 100
    vc = ctx.guild.voice_client; now = music_now.get(ctx.guild.id)
    if vc and now and (vc.is_playing() or vc.is_paused()):
        elapsed = time.time() - music_started.get(ctx.guild.id, time.time())
        if ctx.guild.id in music_paused_at:
            elapsed -= time.time() - music_paused_at[ctx.guild.id]
        music_restart[ctx.guild.id] = (now, max(0, elapsed)); vc.stop()
    await ctx.send(f"🔊 Volume: **{persen}%**")

@tree.error
async def on_tree_error(interaction: discord.Interaction, error):
    print(f"ERROR: {error}")
    msg = "❌ Kamu gak punya permission buat command ini!" if isinstance(error, app_commands.MissingPermissions) else f"❌ Error: {error}"
    if not interaction.response.is_done():
        try:
            await interaction.response.send_message(msg, ephemeral=True)
        except:
            pass

for f, d in [(CONFIG_FILE, {}), (GLOBALBAN_FILE, []), (LEVEL_FILE, {}), (PREFIX_FILE, {})]:
    if not os.path.exists(f):
        save_json(f, d)

# ===== RECORD VOICE (LINTAS SERVER) =====
import wave, threading, subprocess
from array import array
try:
    from discord.ext import voice_recv
except ImportError:
    voice_recv = None

if not discord.opus.is_loaded():
    for nama_lib in ("libopus.so.0", "libopus.so", "/usr/lib/x86_64-linux-gnu/libopus.so.0"):
        try:
            discord.opus.load_opus(nama_lib)
            print(f"Opus loaded: {nama_lib}")
            break
        except Exception as e:
            print(f"Opus gagal {nama_lib}: {e}")
            

if voice_recv is not None:
    try:
        import davey
        from discord.ext.voice_recv import opus as _vr_opus
        _orig_decode_packet = _vr_opus.PacketDecoder._decode_packet
        def _dave_decode_packet(self, packet):
            try:
                data = packet.decrypted_data
                if data and data.endswith(b'\xfa\xfa'):
                    for vc in list(bot.voice_clients):
                        state = getattr(vc, '_connection', None)
                        sess = getattr(state, 'dave_session', None)
                        if not sess or not getattr(state, 'dave_protocol_version', 0):
                            continue
                        uid = None
                        for attr in ('_ssrc_to_id', 'ssrc_to_id'):
                            m = getattr(state, attr, None)
                            if isinstance(m, dict):
                                uid = m.get(packet.ssrc) or m.get(str(packet.ssrc))
                        if uid is None and hasattr(vc, '_get_id_from_ssrc'):
                            try:
                                uid = vc._get_id_from_ssrc(packet.ssrc)
                            except Exception:
                                pass
                        if uid:
                            packet.decrypted_data = sess.decrypt(int(uid), davey.MediaType.audio, data)
                            break
            except Exception as e:
                print('DAVE decrypt gagal:', e)
                packet.decrypted_data = b'\xf8\xff\xfe'
            try:
                return _orig_decode_packet(self, packet)
            except Exception:
                packet.decrypted_data = b'\xf8\xff\xfe'
                return _orig_decode_packet(self, packet)
        _vr_opus.PacketDecoder._decode_packet = _dave_decode_packet
        print('DAVE patch aktif')
    except Exception as e:
        print('DAVE patch gagal:', e)

record_sessions = {}  # guild_id tujuan -> session
RECORD_CHUNK = 900    # 15 menit

class MixSink(voice_recv.AudioSink if voice_recv else object):
    def __init__(self):
        self.buf = bytearray()
        self.start = time.monotonic()
        self.lock = threading.Lock()
        self.base = {}
        self.last = {}
    def wants_opus(self):
        return False
    def write(self, user, data):
        if not user or user.bot or not data.pcm:
            return
        ts = getattr(data.packet, 'timestamp', None)
        if ts is None:
            pos = int((time.monotonic() - self.start) / 0.02) * 3840
        else:
            if user.id not in self.base:
                off = int((time.monotonic() - self.start) / 0.02) * 3840
                self.base[user.id] = (ts, off)
            first_ts, off = self.base[user.id]
            diff = (ts - first_ts) & 0xFFFFFFFF
            if diff > 0x80000000:
                diff -= 0x100000000
            pos = off + diff * 4
        if pos < 0:
            return
        last = self.last.get(user.id)
        if last is not None and abs(pos - last) <= 3840 * 5:
            pos = last
        with self.lock:
            need = pos + len(data.pcm)
            if len(self.buf) < need:
                self.buf.extend(b"\x00" * (need - len(self.buf)))
            if audioop:
                self.buf[pos:need] = audioop.add(bytes(self.buf[pos:need]), data.pcm, 2)
            else:
                lama = array("h"); lama.frombytes(bytes(self.buf[pos:need]))
                baru = array("h"); baru.frombytes(data.pcm[:len(lama) * 2])
                for i in range(len(lama)):
                    lama[i] = max(-32768, min(32767, lama[i] + baru[i]))
                self.buf[pos:need] = lama.tobytes()
            self.last[user.id] = need
    def cleanup(self):
        pass

async def kirim_rekaman(session):
    sink = session["sink"]
    if not sink or len(sink.buf) < 3840:
        return
    session["part"] += 1
    nama = f"rekaman-{session['guild'].name}-{session['part']}"
    wav, mp3 = f"/tmp/{nama}.wav", f"/tmp/{nama}.mp3"
    with wave.open(wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
        w.writeframes(bytes(sink.buf))
    hasil = await asyncio.to_thread(subprocess.run,
        [FFMPEG_EXE, "-y", "-i", wav, "-codec:a", "libmp3lame", "-b:a", "64k", mp3],
        capture_output=True)
    file_kirim = mp3 if hasil.returncode == 0 and os.path.exists(mp3) else wav
    try:
        await session["asal"].send(
            f"🎙️ Rekaman **{session['guild'].name}** bagian {session['part']}",
            file=discord.File(file_kirim))
    except Exception as e:
        print(f"Kirim rekaman error: {e}")
    for f in (wav, mp3):
        if os.path.exists(f):
            os.remove(f)

async def putar_chunk(guild_id):
    while guild_id in record_sessions:
        await asyncio.sleep(RECORD_CHUNK)
        session = record_sessions.get(guild_id)
        if not session:
            return
        vc = session["vc"]
        if vc.is_listening():
            vc.stop_listening()
        await kirim_rekaman(session)
        if guild_id in record_sessions and vc.is_connected():
            session["sink"] = MixSink()
            vc.listen(session["sink"])

def boleh_record(user_id, guild):
    member = guild.get_member(user_id)
    return bool(member and (member.id == guild.owner_id or member.guild_permissions.administrator))

async def server_autocomplete(interaction, current):
    hasil = []
    for g in bot.guilds:
        if boleh_record(interaction.user.id, g) and current.lower() in g.name.lower():
            hasil.append(app_commands.Choice(name=g.name[:100], value=str(g.id)))
    return hasil[:25]

async def channel_autocomplete(interaction, current):
    guild = bot.get_guild(int(interaction.namespace.server or 0))
    if not guild:
        return []
    return [app_commands.Choice(name=c.name[:100], value=str(c.id))
            for c in guild.voice_channels if current.lower() in c.name.lower()][:25]

record_group = app_commands.Group(name="record", description="Rekam voice channel")

@record_group.command(name="start", description="Mulai ngerekam voice (Admin server tujuan)")
@app_commands.describe(server="Server tujuan", channel="Voice channel tujuan")
@app_commands.autocomplete(server=server_autocomplete, channel=channel_autocomplete)
async def record_start(interaction, server: str, channel: str):
    if voice_recv is None:
        return await interaction.response.send_message("❌ `discord-ext-voice-recv` belum keinstall. Cek requirements.txt.", ephemeral=True)
    guild = bot.get_guild(int(server))
    target = guild.get_channel(int(channel)) if guild else None
    if not guild or not target:
        return await interaction.response.send_message("❌ Server/channel nggak ketemu.", ephemeral=True)
    if not boleh_record(interaction.user.id, guild):
        return await interaction.response.send_message("❌ Kamu bukan admin/owner di server itu.", ephemeral=True)
    if guild.id in record_sessions:
        return await interaction.response.send_message("❌ Server itu lagi direkam.", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    vc = guild.voice_client
    if vc and not isinstance(vc, voice_recv.VoiceRecvClient):
        await vc.disconnect(force=True); vc = None
    if not vc:
        vc = await target.connect(cls=voice_recv.VoiceRecvClient)
    elif vc.channel != target:
        await vc.move_to(target)
    session = {"guild": guild, "vc": vc, "asal": interaction.channel,
               "sink": MixSink(), "part": 0}
    record_sessions[guild.id] = session
    vc.listen(session["sink"])
    session["task"] = asyncio.create_task(putar_chunk(guild.id))
    try:
        await target.send("🔴 **Lagi direkam ya.** Rekaman dimulai oleh admin server ini. Kalau nggak setuju, keluar voice dulu.")
    except Exception:
        pass
    await interaction.followup.send(f"🔴 Ngerekam **{target.name}** di **{guild.name}**. File mp3 dikirim ke channel ini tiap 15 menit.", ephemeral=True)

@record_group.command(name="stop", description="Berhenti ngerekam")
@app_commands.describe(server="Server yang lagi direkam")
@app_commands.autocomplete(server=server_autocomplete)
async def record_stop(interaction, server: str):
    guild = bot.get_guild(int(server))
    session = record_sessions.pop(guild.id, None) if guild else None
    if not session:
        return await interaction.response.send_message("❌ Server itu lagi nggak direkam.", ephemeral=True)
    if not boleh_record(interaction.user.id, guild):
        record_sessions[guild.id] = session
        return await interaction.response.send_message("❌ Kamu bukan admin/owner di server itu.", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    session["task"].cancel()
    vc = session["vc"]
    if vc.is_listening():
        vc.stop_listening()
    await kirim_rekaman(session)
    await vc.disconnect()
    await interaction.followup.send("⏹️ Rekaman berhenti, file terakhir udah dikirim di atas.", ephemeral=True)

tree.add_command(record_group)

import traceback

@tree.error
async def on_tree_error(interaction, error):
    traceback.print_exception(type(error), error, error.__traceback__)
    

from discord.ext import tasks
import itertools

_status_list = itertools.cycle([
    (discord.ActivityType.watching, "🌙 server terlelap"),
    (discord.ActivityType.listening, "🎵 musik tengah malam"),
    (discord.ActivityType.playing, "✨ /help"),
    (discord.ActivityType.competing, "💤 siapa paling begadang"),
])

@tasks.loop(seconds=30)
async def rotate_status():
    tipe, teks = next(_status_list)
    await bot.change_presence(activity=discord.Activity(type=tipe, name=teks))

@rotate_status.before_loop
async def _before_rotate():
    await bot.wait_until_ready()

@bot.listen()
async def on_ready():
    if not rotate_status.is_running():
        rotate_status.start()
    if not voice_xp.is_running():
        voice_xp.start()

@tasks.loop(minutes=1)
async def voice_xp():
    data = load_json(LEVEL_FILE, {})
    berubah = False
    naik = []
    for guild in bot.guilds:
        cfg = get_guild_config(guild.id)
        if not cfg.get("level_enabled", True):
            continue
        jumlah = int(cfg.get("voice_xp", 10))
        if jumlah <= 0:
            continue
        for vc in guild.voice_channels:
            manusia = [m for m in vc.members if not m.bot]
            if len(manusia) < 2:
                continue
            for m in manusia:
                vs = m.voice
                if not vs or vs.self_mute or vs.self_deaf or vs.mute or vs.deaf:
                    continue
                gid, uid = str(guild.id), str(m.id)
                user = data.setdefault(gid, {}).setdefault(uid, {"xp": 0, "level": 1})
                user["xp"] += jumlah
                need = user["level"] * 100
                leveled = False
                while user["xp"] >= need:
                    user["xp"] -= need; user["level"] += 1
                    need = user["level"] * 100; leveled = True
                berubah = True
                if leveled:
                    naik.append((guild, cfg, m, user["level"]))
    if berubah:
        save_json(LEVEL_FILE, data)
    for guild, cfg, m, lvl in naik:
        roles_baru = await give_level_roles(m, cfg, lvl)
        ch = guild.get_channel(int(cfg["level_channel"])) if cfg.get("level_channel") else None
        ch = ch or guild.system_channel
        if ch:
            try:
                await ch.send(tr({"language": get_user_lang(m.id)}, "level_up_voice", user=m.mention, level=lvl, brand=BRAND) + (tr({"language": get_user_lang(m.id)}, "got_role", roles=", ".join(r.mention for r in roles_baru)) if roles_baru else ""))
            except Exception:
                pass

@voice_xp.before_loop
async def _before_voice_xp():
    await bot.wait_until_ready()



async def give_level_roles(member, cfg, level):
    got = []
    for lvl_str, rid in cfg.get("level_roles", {}).items():
        if level >= int(lvl_str):
            role = member.guild.get_role(int(rid))
            if role and role not in member.roles:
                try:
                    await member.add_roles(role, reason=f"Level {lvl_str}")
                    got.append(role)
                except Exception:
                    pass
    return got

@bot.tree.command(name="setlevelrole", description="Atur role reward untuk level tertentu (admin)")
async def setlevelrole(interaction: discord.Interaction, level: int, role: discord.Role):
    if not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message(tr({"language": get_user_lang(interaction.user.id)}, "admin_only"), ephemeral=True)
    if role >= interaction.guild.me.top_role:
        return await interaction.response.send_message(tr({"language": get_user_lang(interaction.user.id)}, "role_too_high", role=role.mention), ephemeral=True)
    data = load_config()
    cfg = data.setdefault(str(interaction.guild_id), {})
    cfg.setdefault("level_roles", {})[str(level)] = str(role.id)
    save_config(data)
    await interaction.response.send_message(tr({"language": get_user_lang(interaction.user.id)}, "set_role_ok", level=level, role=role.mention))

@bot.tree.command(name="levelroles", description="Lihat daftar role reward level")
async def levelroles(interaction: discord.Interaction):
    cfg = get_guild_config(interaction.guild_id)
    roles = cfg.get("level_roles", {})
    if not roles:
        return await interaction.response.send_message(tr({"language": get_user_lang(interaction.user.id)}, "no_roles"))
    lines = []
    for lvl in sorted(roles, key=int):
        role = interaction.guild.get_role(int(roles[lvl]))
        lines.append(f"Level **{lvl}** - {role.mention if role else tr({"language": get_user_lang(interaction.user.id)}, "role_deleted")}")
    await interaction.response.send_message(embed=make_embed(tr({"language": get_user_lang(interaction.user.id)}, "roles_title"), "\n".join(lines)))

@bot.tree.command(name="dellevelrole", description="Hapus role reward level tertentu (admin)")
async def dellevelrole(interaction: discord.Interaction, level: int):
    if not interaction.user.guild_permissions.administrator:
        return await interaction.response.send_message(tr({"language": get_user_lang(interaction.user.id)}, "admin_only"), ephemeral=True)
    data = load_config()
    cfg = data.setdefault(str(interaction.guild_id), {})
    if cfg.get("level_roles", {}).pop(str(level), None) is None:
        return await interaction.response.send_message(tr({"language": get_user_lang(interaction.user.id)}, "del_role_none", level=level), ephemeral=True)
    save_config(data)
    await interaction.response.send_message(tr({"language": get_user_lang(interaction.user.id)}, "del_role_ok", level=level))



def get_user_lang(user_id):
    return load_config().get("_users", {}).get(str(user_id), {}).get("language", "en")

LANG = {
    "id": {
        "level_up": "🌙 GG {user}, naik ke **Level {level}** di {brand}!",
        "level_up_voice": "🎙️ GG {user}, naik ke **Level {level}** dari voice di {brand}!",
        "got_role": " Dapet role {roles}",
        "admin_only": "Khusus admin ya.",
        "role_too_high": "Role {role} posisinya di atas role bot, geser role bot ke atas dulu.",
        "set_role_ok": "Siap, Level **{level}** dapet role {role}.",
        "no_roles": "Belum ada role reward. Admin bisa atur pakai `/setlevelrole`.",
        "role_deleted": "role terhapus",
        "roles_title": "ROLE REWARD LEVEL",
        "del_role_none": "Level {level} memang nggak ada reward-nya.",
        "del_role_ok": "Reward Level **{level}** dihapus.",
        "lang_ok": "Bahasa kamu diganti ke **Indonesia**.",
        "lang_bad": "Pilih `english` atau `indonesia` ya.",
    },
    "en": {
        "level_up": "🌙 GG {user}, you reached **Level {level}** in {brand}!",
        "level_up_voice": "🎙️ GG {user}, you reached **Level {level}** from voice in {brand}!",
        "got_role": " You got the role {roles}",
        "admin_only": "Admins only.",
        "role_too_high": "The {role} role is above the bot's role, move the bot's role up first.",
        "set_role_ok": "Done, Level **{level}** now rewards {role}.",
        "no_roles": "No role rewards yet. Admins can set one with `/setlevelrole`.",
        "role_deleted": "deleted role",
        "roles_title": "LEVEL ROLE REWARDS",
        "del_role_none": "Level {level} has no reward set.",
        "del_role_ok": "Level **{level}** reward removed.",
        "lang_ok": "Your language is set to **English**.",
        "lang_bad": "Please choose `english` or `indonesia`.",
    },
}

def tr(cfg, key, **kw):
    lang = cfg.get("language", "id")
    text = LANG.get(lang, LANG["id"]).get(key, LANG["id"].get(key, key))
    return text.format(**kw) if kw else text

@bot.tree.command(name="setlanguage", description="Set your language: english / indonesia")
async def setlanguage(interaction: discord.Interaction, language: str):
    cfg = {"language": get_user_lang(interaction.user.id)}
    code = {"english": "en", "en": "en", "indonesia": "id", "id": "id"}.get(language.lower())
    if not code:
        return await interaction.response.send_message(tr(cfg, "lang_bad"), ephemeral=True)
    data = load_config()
    data.setdefault("_users", {}).setdefault(str(interaction.user.id), {})["language"] = code
    save_config(data)
    await interaction.response.send_message(tr({"language": code}, "lang_ok"))

bot.run(TOKEN)
