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
GAME_FILE = "game.json"
ELEMENTS_FILE = "elements.json"
CARDS_DIR = "cards"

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
    print("Files:", os.listdir("."))
    print("Kartu terdeteksi:", len(scan_cards()))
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
    level = add_xp(message)
    if level:
        await message.channel.send(f"🌙 GG {message.author.mention}, naik ke **Level {level}** di {BRAND}!")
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
    for key in ["global_channel", "autoroles", "selfroles", "prefix"]:
        if old.get(key):
            data[gid][key] = old[key]
    save_config(data)
    embed = make_embed("✅ SETUP BERHASIL!", f"Bot udah di-setting untuk **{interaction.guild.name}**", 0x2ecc71)
    embed.add_field(name="📢 Welcome", value=welcome.mention, inline=False)
    embed.add_field(name="💔 Goodbye", value=(goodbye or welcome).mention, inline=False)
    embed.add_field(name="🚨 Laporan", value=laporan.mention, inline=False)
    embed.add_field(name="🛡️ Staff Role", value=staff_role.mention, inline=False)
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
    top = sorted(data.items(), key=lambda x: (x[1]["level"], x[1]["xp"]), reverse=True)[:10]
    lines = [f"**{i}.** <@{uid}> - Level {v['level']} ({v['xp']} XP)" for i, (uid, v) in enumerate(top, 1)]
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

def help_embed(kategori, prefix):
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
        return make_embed(f"🎴 {BRAND.upper()} - GAME TENSURA",
            "`/profile` - profile, title, tower, token kamu\n"
            "`/daily` - ambil 500 Magicule harian\n"
            "`/summon` - summon bawahan (100 Magicule)\n"
            "`/collection` - lihat koleksi kartu kamu\n"
            "`/absorb` - serap duplikat jadi Magicule\n"
            "`/tower` - Battle Tower solo / tim\n"
            "`/exchange` - tukar 2 Exclusive Token jadi kartu Exclusive")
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
            "`/setprefix` - ganti prefix musik server")
    return make_embed(f"🌙 {BRAND.upper()} - HELP",
        "Halo! Pilih kategori di menu bawah buat lihat command-nya ya 👇\n\n"
        "👤 **Member** - command buat semua orang\n"
        "🎴 **Game Tensura** - summon, tower, collection\n"
        "🎵 **Musik (Slash)** - musik pakai `/`\n"
        "🎵 **Musik (Prefix)** - musik pakai prefix kamu\n"
        "🌐 **Global Chat** - chat antar server\n"
        "🛡️ **Staff** - khusus staff\n"
        "👑 **Admin** - khusus admin")

class HelpSelect(discord.ui.Select):
    def __init__(self, owner_id, prefix):
        self.owner_id = owner_id
        self.prefix = prefix
        options = [
            discord.SelectOption(label="Beranda", value="home", emoji="🌙", description="Balik ke menu utama"),
            discord.SelectOption(label="Member", value="member", emoji="👤", description="Command buat semua orang"),
            discord.SelectOption(label="Game Tensura", value="game", emoji="🎴", description="Summon, tower, collection"),
            discord.SelectOption(label="Musik (Slash)", value="musik_slash", emoji="🎵", description="Musik pakai /"),
            discord.SelectOption(label="Musik (Prefix)", value="musik_prefix", emoji="🎧", description="Musik pakai prefix kamu"),
            discord.SelectOption(label="Global Chat", value="global", emoji="🌐", description="Chat antar server"),
            discord.SelectOption(label="Staff", value="staff", emoji="🛡️", description="Khusus staff"),
            discord.SelectOption(label="Admin", value="admin", emoji="👑", description="Khusus admin"),
        ]
        super().__init__(placeholder="Pilih kategori command...", options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message("❌ Ini menu help punya orang lain, ketik `/help` sendiri ya.", ephemeral=True)
        await interaction.response.edit_message(embed=help_embed(self.values[0], self.prefix), view=self.view)

class HelpView(discord.ui.View):
    def __init__(self, owner_id, prefix):
        super().__init__(timeout=180)
        self.add_item(HelpSelect(owner_id, prefix))

@tree.command(name="help", description="Lihat semua command bot")
async def help_cmd(interaction: discord.Interaction):
    prefix = load_json(PREFIX_FILE, {}).get(str(interaction.user.id)) or get_guild_config(interaction.guild_id).get("prefix", "md!")
    await interaction.response.send_message(embed=help_embed("home", prefix), view=HelpView(interaction.user.id, prefix))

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

# ===== GAME TENSURA =====
RARITIES = ["Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic", "Divine", "Transcendent", "Eternal", "Exclusive"]
RARITY_INFO = {
    "Common":       {"chance": 35,  "power": (10, 30),   "absorb": 20,   "color": 0x95a5a6},
    "Uncommon":     {"chance": 25,  "power": (30, 55),   "absorb": 35,   "color": 0x2ecc71},
    "Rare":         {"chance": 18,  "power": (55, 90),   "absorb": 60,   "color": 0x3498db},
    "Epic":         {"chance": 10,  "power": (90, 140),  "absorb": 120,  "color": 0x9b59b6},
    "Legendary":    {"chance": 6,   "power": (140, 210), "absorb": 250,  "color": 0xf1c40f},
    "Mythic":       {"chance": 3.5, "power": (210, 300), "absorb": 500,  "color": 0xe67e22},
    "Divine":       {"chance": 1.8, "power": (300, 420), "absorb": 900,  "color": 0xecf0f1},
    "Transcendent": {"chance": 0.6, "power": (420, 580), "absorb": 1800, "color": 0x7fdbff},
    "Eternal":      {"chance": 0.1, "power": (580, 800), "absorb": 4000, "color": 0xff6bff},
    "Exclusive":    {"chance": 0,   "power": (500, 700), "absorb": 0,    "color": 0xff8fab},
}
ELEMENT_EMOJI = {"Fire": "🔥", "Water": "💧", "Lightning": "⚡", "Wind": "🌪️", "Earth": "🪨", "Light": "✨", "Dark": "🌑", "Time": "⏳", "Space": "🌌", "Void": "🕳️"}
ELEMENT_BEATS = {"Water": "Fire", "Fire": "Wind", "Wind": "Earth", "Earth": "Lightning", "Lightning": "Water", "Light": "Dark", "Dark": "Light", "Time": "Space", "Space": "Void", "Void": "Time"}
def beats(a, b):
    return ELEMENT_BEATS.get(a) == b
DEFAULT_ELEMENTS = {
    "rimuru tempest": "Water", "chloe aubert": "Time", "kurobe": "Fire", "ranga": "Lightning",
    "benimaru": "Fire", "shion": "Dark", "shuna": "Light", "milim nava": "Space",
    "veldora tempest": "Lightning", "diablo": "Dark", "guy crimson": "Dark", "gobta": "Wind",
    "souei": "Dark", "hakurou": "Wind", "goblin biasa": "Earth", "direwolf": "Wind", "slime liar": "Water",
}
CONDITIONS = [("very poor", 0.8, 20), ("poor", 0.9, 30), ("good", 1.0, 30), ("very good", 1.1, 15), ("mint", 1.2, 5)]
CONDITION_STARS = {"mint": "★★★★★", "very good": "★★★★☆", "excellent": "★★★★☆", "good": "★★★☆☆", "poor": "★★☆☆☆", "very poor": "★☆☆☆☆"}
DEFAULT_CARDS = [
    ("Goblin Biasa", "Common"), ("Direwolf", "Common"), ("Slime Liar", "Common"),
    ("Gobta", "Uncommon"), ("Kurobe", "Rare"), ("Ranga", "Rare"), ("Shuna", "Rare"),
    ("Benimaru", "Epic"), ("Shion", "Epic"), ("Souei", "Epic"), ("Hakurou", "Epic"),
    ("Milim Nava", "Legendary"), ("Veldora Tempest", "Legendary"), ("Diablo", "Mythic"),
    ("Chloe Aubert", "Divine"), ("Guy Crimson", "Transcendent"), ("Rimuru Tempest", "Eternal"),
]
AFFIXES = [
    ("Swift", "Enemy +20% SPD", "spd"), ("Fierce", "Enemy +20% ATK", "atk"),
    ("Tough", "Enemy +20% DEF", "def"), ("Vital", "Enemy +20% HP", "hp"),
    ("Calm", "Tidak ada efek", None),
]

def element_of(nama):
    data = load_json(ELEMENTS_FILE, {})
    gabungan = {**DEFAULT_ELEMENTS, **{k.lower(): v for k, v in data.items()}}
    if nama.lower() in gabungan:
        return gabungan[nama.lower()]
    return random.Random(nama.lower()).choice(list(ELEMENT_EMOJI.keys()))

def scan_cards():
    hasil = []
    for rarity in RARITIES:
        folder = os.path.join(CARDS_DIR, rarity.lower())
        if os.path.isdir(folder):
            for f in sorted(os.listdir(folder)):
                if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")):
                    nama = os.path.splitext(f)[0].replace("_", " ").replace("-", " ").title()
                    hasil.append({"nama": nama, "rarity": rarity, "file": os.path.join(folder, f)})
    if not hasil:
        hasil = [{"nama": n, "rarity": r, "file": None} for n, r in DEFAULT_CARDS]
    return hasil

def make_card(template):
    info = RARITY_INFO[template["rarity"]]
    condition, mult, _ = random.choices(CONDITIONS, weights=[c[2] for c in CONDITIONS])[0]
    power = int(random.randint(*info["power"]) * mult)
    element = element_of(template["nama"])
    return {
        "nama": template["nama"], "rarity": template["rarity"], "file": template.get("file"),
        "element": element, "condition": condition, "power": power,
        "hp": int(power * random.uniform(5.5, 6.5)), "atk": int(power * random.uniform(0.5, 0.6)),
        "def": int(power * random.uniform(0.3, 0.4)), "spd": int(40 + power * random.uniform(0.15, 0.25)), "serial": f"{random.randint(0, 999999):06d}"
    }

def ensure_stats(card):
    if "hp" not in card:
        p = card.get("power", 20)
        card.update({"element": element_of(card["nama"]), "condition": "good",
                     "hp": p * 6, "atk": int(p * 0.55), "def": int(p * 0.35), "spd": int(40 + p * 0.2)})
    return card

def get_player(guild_id, user_id):
    data = load_json(GAME_FILE, {})
    gid, uid = str(guild_id), str(user_id)
    data.setdefault(gid, {}).setdefault(uid, {})
    p = data[gid][uid]
    for k, v in {"coin": 500, "cards": [], "daily": 0, "burned": 0, "menang": 0, "kalah": 0,
                 "token": 0, "floor": 1, "level": 1, "best_floor": 1, "stamina": 20, "stamina_time": time.time()}.items():
        p.setdefault(k, v)
    # stamina regen: 1 tiap 10 menit, maks 20
    lewat = int((time.time() - p["stamina_time"]) // 600)
    if lewat > 0 and p["stamina"] < 20:
        p["stamina"] = min(20, p["stamina"] + lewat)
        p["stamina_time"] = time.time()
    save_json(GAME_FILE, data)
    return p

def save_player(guild_id, user_id, player):
    data = load_json(GAME_FILE, {})
    data.setdefault(str(guild_id), {})[str(user_id)] = player
    save_json(GAME_FILE, data)

def title_dari_level(level):
    if level >= 30: return "🐉 True Dragon"
    if level >= 20: return "👑 Demon Lord"
    if level >= 15: return "😈 Demon Peer"
    if level >= 10: return "🔥 Kijin"
    if level >= 5: return "🌸 Tempest Citizen"
    return "💧 Slime"

def card_line(c):
    c = ensure_stats(c)
    return f"{ELEMENT_EMOJI.get(c['element'], '❔')} **{c['nama']}** `#{c.get('serial', '------')}` • {c['rarity']} • {c['condition']}\n❤️ {c['hp']}  ⚔️ {c['atk']}  🛡️ {c['def']}  💨 {c['spd']}"

def attach_card(embed, card):
    path = card.get("file")
    if path and os.path.exists(path):
        filename = os.path.basename(path)
        embed.set_image(url=f"attachment://{filename}")
        return discord.File(path, filename=filename)
        return discord.utils.MISSING

@tree.command(name="profile", description="Lihat profile kamu")
async def profile(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    lvl_data = load_json(LEVEL_FILE, {}).get(str(interaction.guild_id), {})
    me = lvl_data.get(str(member.id), {"xp": 0, "level": 1})
    urutan = sorted(lvl_data.items(), key=lambda x: (x[1]["level"], x[1]["xp"]), reverse=True)
    rank = next((i for i, (uid, _) in enumerate(urutan, 1) if uid == str(member.id)), "-")
    player = get_player(interaction.guild_id, member.id)
    need = me["level"] * 100
    persen = int(me["xp"] / need * 100) if need else 0
    bar = "▬" * (persen // 10) + "▭" * (10 - persen // 10)
    terkuat = max(player["cards"], key=lambda c: c["power"], default=None)
    embed = discord.Embed(title=f"💧 {member.display_name} • Profile", color=COLOR)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="🌌 Title", value=f"`{title_dari_level(me['level'])}`", inline=False)
    embed.add_field(name="📈 Level", value=f"**Level {me['level']}**\n{bar} {persen}%\n`{me['xp']}/{need} EXP`", inline=False)
    embed.add_field(name="🏆 Rank Server", value=f"#{rank} dari {len(urutan)} member", inline=True)
    embed.add_field(name="✨ Magicule", value=f"{player['coin']:,}", inline=True)
    embed.add_field(name="🩷 Exclusive Token", value=str(player["token"]), inline=True)
    embed.add_field(name="🎴 Collection", value=f"{len(player['cards'])} kartu", inline=True)
    embed.add_field(name="💧 Absorbed", value=str(player["burned"]), inline=True)
    embed.add_field(name="🔋 Stamina", value=f"{player['stamina']}/20", inline=True)
    embed.add_field(name="🏰 Battle Tower", value=f"Floor {player['floor']} • Level {player['level']}/30", inline=True)
    embed.add_field(name="⚔️ Battle", value=f"{player['menang']}W / {player['kalah']}L", inline=True)
    embed.add_field(name="🩷 Token Berikutnya", value=f"{player['menang'] % 40}/40 kemenangan", inline=True)
    if terkuat:
        embed.add_field(name="⭐ Bawahan Terkuat", value=card_line(terkuat), inline=False)
    embed.set_footer(text=f"made by Izawa • {BRAND} 🌙")
    embed.timestamp = discord.utils.utcnow()
    await interaction.response.send_message(embed=embed)

@tree.command(name="daily", description="Ambil 500 Magicule harian")
async def daily(interaction: discord.Interaction):
    player = get_player(interaction.guild_id, interaction.user.id)
    sisa = 86400 - (time.time() - player["daily"])
    if sisa > 0:
        jam, menit = int(sisa // 3600), int(sisa % 3600 // 60)
        return await interaction.response.send_message(f"⏰ Udah diambil hari ini. Balik lagi dalam **{jam} jam {menit} menit**.", ephemeral=True)
    player["daily"] = time.time()
    player["coin"] += 500
    save_player(interaction.guild_id, interaction.user.id, player)
    await interaction.response.send_message(embed=make_embed("✨ Daily Claim!", f"+**500 Magicule**\nSaldo kamu: **{player['coin']:,}** ✨"))

@tree.command(name="summon", description="Summon bawahan random (100 Magicule)")
async def summon(interaction: discord.Interaction):
    player = get_player(interaction.guild_id, interaction.user.id)
    if player["coin"] < 100:
        return await interaction.response.send_message(f"❌ Magicule kurang! Kamu punya **{player['coin']}**, butuh 100. Ambil `/daily` dulu.", ephemeral=True)
    pool = [c for c in scan_cards() if c["rarity"] != "Exclusive"]
    rarity = random.choices([r for r in RARITIES if r != "Exclusive"],
                            weights=[RARITY_INFO[r]["chance"] for r in RARITIES if r != "Exclusive"])[0]
    pilihan = [c for c in pool if c["rarity"] == rarity] or pool
    kartu = make_card(random.choice(pilihan))
    player["coin"] -= 100
    player["cards"].append(kartu)
    save_player(interaction.guild.id, interaction.user.id, player)
    card=kartu
    jumlah = sum(1 for c in player["cards"] if c["nama"] == card["nama"])
    status = "✨ New card!" if jumlah == 1 else f"📦 Duplicate (x{jumlah})"
    embed = make_embed(f"🎴 {card['nama']}", f"{interaction.user.mention} mendapatkan kartu baru!", RARITY_INFO[rarity]["color"])
    embed.add_field(name="💎 Rarity", value=f"💎 {rarity}")
    embed.add_field(name="🔮 Element", value=f"{ELEMENT_EMOJI.get(card['element'], '❓')} {card['element']}", inline=True)
    embed.add_field(name="📌 Status", value=status, inline=True)
    embed.add_field(name="🛡️ Condition", value=f"{CONDITION_STARS.get(card['condition'].lower(), '')} {card['condition'].title()}")
    embed.add_field(name="🔢 Code", value=f"`#{card.get('serial', '------')}`", inline=True)
    embed.add_field(name="🎴 Card", value=f"#{len(player['cards'])}", inline=True)
    embed.add_field(name="📊 Stats", value=f"❤️ HP **{card['hp']}**\n⚔️ ATK **{card['atk']}**\n🛡️ DEF **{card['def']}**\n💨 SPD **{card['spd']}**\n💥 Power **{card['power']}**", inline=False)
    file = attach_card(embed, card)
    if file is discord.utils.MISSING:
        await interaction.response.send_message(embed=embed)
    else:
        await interaction.response.send_message(embed=embed, **({"file": file} if file else {}))

class CollectionView(discord.ui.View):
    def __init__(self, member, cards):
        super().__init__(timeout=180)
        self.member = member
        self.cards = cards
        self.page = 0
        self.pages = max(1, (len(cards) + 9) // 10)

    def embed(self):
        unik = len(set(c["nama"] for c in self.cards))
        e = discord.Embed(title=f"📦 Total {len(self.cards)} • Unik {unik}", description="Sorted by **Newest**", color=0x5865F2)
        e.set_author(name=f"{self.member.display_name}'s collection", icon_url=self.member.display_avatar.url)
        lines = []
        for c in self.cards[self.page * 10:(self.page + 1) * 10]:
            stars = CONDITION_STARS.get(c["condition"].lower(), "")
            lines.append(f"{ELEMENT_EMOJI.get(c['element'], '❓')} **{c['nama']}**  Lv.{c.get('lv', 1)}\n`#{c.get('serial', '------')}` {stars} ♡0  {c['rarity']}")
        e.add_field(name="\u200b", value="\n".join(lines), inline=False)
        e.set_footer(text=f"Page {self.page + 1}/{self.pages} • Midnight-Dream")
        return e

        @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
        async def prev_btn(self, interaction, button):
            self.page = max(0, self.page - 1)
            await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction, button):
            self.page = min(self.pages - 1, self.page + 1)
            await interaction.response.edit_message(embed=self.embed(), view=self)
        
@tree.command(name="collection", description="Lihat koleksi bawahan kamu")
async def collection(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    player = get_player(interaction.guild_id, member.id)
    if not player["cards"]:
        return await interaction.response.send_message(f"❌ {member.display_name} belum punya bawahan. Summon pakai `/summon`!", ephemeral=True)
    view = CollectionView(member, list(reversed(player["cards"])))
    await interaction.response.send_message(embed=view.embed(), view=view)

@tree.command(name="absorb", description="Serap bawahan duplikat jadi Magicule (Predator)")
async def absorb(interaction: discord.Interaction):
    player = get_player(interaction.guild_id, interaction.user.id)
    if not player["cards"]:
        return await interaction.response.send_message("❌ Kamu belum punya bawahan.", ephemeral=True)
    terbaik, diserap, dapet = {}, 0, 0
    for c in player["cards"]:
        kunci = (c["nama"], c["rarity"])
        if c["rarity"] == "Exclusive":
            terbaik.setdefault(("exclusive", id(c)), c)
        elif kunci not in terbaik or c["power"] > terbaik[kunci]["power"]:
            if kunci in terbaik:
                diserap += 1; dapet += RARITY_INFO[terbaik[kunci]["rarity"]]["absorb"]
            terbaik[kunci] = c
        else:
            diserap += 1; dapet += RARITY_INFO[c["rarity"]]["absorb"]
    if diserap == 0:
        return await interaction.response.send_message("❌ Nggak ada duplikat, semua bawahan kamu unik.", ephemeral=True)
    player["cards"] = list(terbaik.values())
    player["coin"] += dapet
    player["burned"] += diserap
    save_player(interaction.guild_id, interaction.user.id, player)
    await interaction.response.send_message(embed=make_embed("💧 Predator Aktif!", f"**{diserap} bawahan** duplikat diserap\n+**{dapet:,} Magicule** ✨\nSaldo: **{player['coin']:,}**"))

# ===== BATTLE TOWER =====
def affix_floor(floor):
    return random.Random(floor * 999).choice(AFFIXES)

def make_opponent(player):
    progres = (player["floor"] - 1) * 30 + player["level"]
    pool = [c for c in scan_cards() if c["rarity"] != "Exclusive"]
    idx = max(0, min(8, progres // 15 + random.choice([-1, 0, 0, 1])))
    rarity = RARITIES[idx]
    pilihan = [c for c in pool if c["rarity"] == rarity] or pool
    template = random.choice(pilihan)
    power = int((18 + progres * 4) * random.uniform(0.85, 1.15))
    if player["level"] == 30:
        power = int(power * 1.5)
    element = element_of(template["nama"])
    musuh = {"nama": template["nama"], "rarity": rarity, "file": template.get("file"), "element": element,
             "condition": random.choice(["poor", "good", "good", "excellent"]), "power": power,
             "hp": int(power * 6), "atk": int(power * 0.55), "def": int(power * 0.35), "spd": int(40 + power * 0.2),
             "lv": progres}
    nama_affix, _, stat = affix_floor(player["floor"])
    if stat:
        musuh[stat] = int(musuh[stat] * 1.2)
    return musuh

def simulate_battle(mine, enemy):
    a, b = dict(mine), dict(enemy)
    a["hp_now"], b["hp_now"] = a["hp"], b["hp"]
    log = []; snaps = []
    urutan = [(a, b, "kamu"), (b, a, "musuh")] if a["spd"] >= b["spd"] else [(b, a, "musuh"), (a, b, "kamu")]
    for ronde in range(1, 31):
        for penyerang, bertahan, pihak in urutan:
            if a["hp_now"] <= 0 or b["hp_now"] <= 0:
                break
            adv = 1.25 if ELEMENT_BEATS.get(penyerang["element"]) == bertahan["element"] else 1.0
            dmg = max(1, int(penyerang["atk"] * 100 / (100 + bertahan["def"]) * random.uniform(0.85, 1.15) * adv))
            bertahan["hp_now"] -= dmg
            tanda = " 💥" if adv > 1 else ""
            log.append(f"R{ronde} {ELEMENT_EMOJI[penyerang['element']]} **{penyerang['nama']}** hit **{dmg}**{tanda} → {bertahan['nama']} ❤️ {max(0, bertahan['hp_now'])}"); snaps.append((a['hp_now'], b['hp_now']))
        if a["hp_now"] <= 0 or b["hp_now"] <= 0:
            break
    return b["hp_now"] <= 0, log, snaps

async def ambil_gambar(path):
    try:
        if str(path).startswith("http"):
            async with aiohttp.ClientSession() as s:
                async with s.get(path) as r:
                    return Image.open(io.BytesIO(await r.read())).convert("RGB")
        return Image.open(path).convert("RGB")
    except Exception:
        return Image.new("RGB", (360, 504), (40, 40, 60))

async def buat_vs(mine, enemy):
    a = await ambil_gambar(mine.get("file"))
    b = await ambil_gambar(enemy.get("file"))
    a = a.resize((360, 504))
    b = b.resize((360, 504))
    kanvas = Image.new("RGB", (760, 504), (20, 20, 30))
    kanvas.paste(a, (0, 0))
    kanvas.paste(b, (400, 0))
    d = ImageDraw.Draw(kanvas)
    d.ellipse((330, 202, 430, 302), fill=(200, 30, 30), outline=(255, 255, 255), width=4)
    try:
        font = ImageFont.load_default(size=48)
    except Exception:
        font = ImageFont.load_default()
    d.text((380, 252), "VS", fill="white", font=font, anchor="mm")
    buf = io.BytesIO()
    kanvas.save(buf, format="PNG")
    buf.seek(0)
    return discord.File(buf, filename="vs.png")

def hp_bar(now, maks):
    isi = max(0, min(10, round(10 * now / max(1, maks))))
    return "🟩" * isi + "⬛" * (10 - isi)
    
class TowerView(discord.ui.View):
    def __init__(self, owner_id, guild_id, mode):
        super().__init__(timeout=180)
        self.owner_id, self.guild_id, self.mode = owner_id, guild_id, mode
        self.jumlah = 1 if mode == "solo" else 3
        self.opponents = []
        self.buat_lawan()

    def buat_lawan(self):
        player = get_player(self.guild_id, self.owner_id)
        for k, v in {"floor": 1, "level": 1, "stamina": 20, "cards": [], "coin": 0, "menang": 0, "kalah": 0, "token": 0, "best_floor": 1}.items(): player.setdefault(k, v)
        self.opponents = [make_opponent(player) for _ in range(self.jumlah)]

    def fighters(self, player):
                return sorted((ensure_stats(c) for c in player.get("cards", [])), key=lambda c: c["power"], reverse=True)[:self.jumlah]

    def embed_preview(self):
        player = get_player(self.guild_id, self.owner_id)
        player.update({k: v for k, v in {"floor": 1, "level": 1, "stamina": 20, "cards": [], "coin": 0}.items() if k not in player})
        affix_name, affix_desc, _ = AFFIXES[player["affix"]] if isinstance(player.get("affix"), int) else AFFIXES[-1]
        judul = "🗼 Battle Tower" if self.mode == "solo" else "🗼 Battle Tower Tim"

        def fmt(c):
            c = ensure_stats(c)
            return (
                f"**{c['nama']}** • {c['element']} • {c.get('condition', 'good')}\n"
                f"HP {c['hp']} • ATK {c['atk']} • DEF {c['def']} • SPD {c['spd']}"
            )

        embed = make_embed(
            judul,
            f"**Floor {player.get('floor, 1')} • Level {player.get('level', 1)}/30**\n"
            f"✨ Affix: **{affix_name}** ({affix_desc})\n"
            f"⚡ Stamina: **{player.get('stamina, 20')}/20** (butuh {self.jumlah})"
        )

        pairs = list(zip(self.fighters(player), self.opponents))
        if not pairs:
            embed.add_field(name="Tim", value="Belum ada kartu yang dipilih.", inline=False)

        for i, (mine, enemy) in enumerate(pairs, 1):
            if beats(mine["element"], enemy["element"]):
                adv = "✅ unggul elemen"
            elif beats(enemy["element"], mine["element"]):
                adv = "⚠️ kalah elemen"
            else:
                adv = "➖ netral"
            label = f"Slot {i}" if self.mode == "tim" else "Pertarungan"
            embed.add_field(
                name=f"{label} • {adv}",
                value=f"{fmt(mine)}\n⚔️ vs\n{fmt(enemy)}"[:1024],
                inline=False
            )

        return embed

    async def cek_pemilik(self, interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("❌ Ini tower punya orang lain, ketik `/tower` sendiri ya.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Fight", emoji="⚔️", style=discord.ButtonStyle.success)
    async def fight(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.cek_pemilik(interaction):
            return
            
        player = get_player(self.guild_id, self.owner_id)
        for k, v in {"floor": 1, "level": 1, "stamina": 20, "cards": [], "coin": 0, "menang": 0, "kalah": 0, "token": 0, "best_floor": 1}.items(): player.setdefault(k, v)
        if player["stamina"] < self.jumlah:
            return await interaction.response.send_message(f"❌ Stamina kurang! Punya **{player['stamina']}**, butuh {self.jumlah}. Nambah 1 tiap 10 menit.", ephemeral=True)
        player["stamina"] -= self.jumlah
        player["stamina_time"] = time.time()
        semua_log, semua_snap, menang_semua = [], [], True
        for i, (mine, enemy) in enumerate(zip(self.fighters(player), self.opponents), 1):
            menang, log, snaps = simulate_battle(mine, enemy)
            if self.mode == "tim":
                semua_log.append(f"**— Slot {i}: {mine['nama']} vs {enemy['nama']} —**")
            semua_log += log; semua_snap += snaps
            if not menang:
                menang_semua = False
                break
        boss = player["level"] == 30
        if menang_semua:
            hadiah = (30 + player["floor"] * 10 + player["level"] * 2) * self.jumlah
            if boss:
                hadiah *= 3
            player["coin"] += hadiah
            player["menang"] += 1
            token_msg = ""
            if player["menang"] % 40 == 0:
                player["token"] += 1
                token_msg = "\n🩷 **+1 Exclusive Token!**"
            if boss:
                player["floor"] += 1
                player["level"] = 1
                player["best_floor"] = max(player["best_floor"], player["floor"])
                naik = f"\n🏰 Naik ke **Floor {player['floor']}**!"
            else:
                player["level"] += 1
                naik = f"\n➡️ Lanjut **Level {player['level']}/30**"
            hasil = f"🏆 **MENANG!** +{hadiah:,} ✨ Magicule{token_msg}{naik}"
            warna = 0x2ecc71
        else:
            player["kalah"] += 1
            hasil = "💀 **KALAH...** Tetap di level ini, summon kartu lebih kuat atau reroll lawannya."
            warna = 0xe74c3c
        save_player(self.guild_id, self.owner_id, player)
        await interaction.response.defer()
        for i, baris in enumerate(semua_log, 1):
            if "sisa HP" in baris:
                sisa = int(baris.rsplit("sisa HP", 1)[1].strip(" )"))
                if f"mukul {enemy['nama']}" in baris:
                    enemy_hp = sisa
                elif f"mukul {mine['nama']}" in baris:
                    mine_hp = sisa
            def bar(cur, maks):
                isi = round(10 * cur / maks) if maks else 0
                return "█" * isi + "░" * (10 - isi)
            teks_live = (
                f"🟦 **You**\n**{mine['nama']}** • {mine['element']}\n"
                f"❤️ {mine_hp}/{mine['hp']} • {round(100*mine_hp/mine['hp'])}%\n{bar(mine_hp, mine['hp'])}\n"
                f"⚔️ {mine['atk']} 🛡️ {mine['def']} 💨 {mine['spd']}\n\n"
                f"🟥 **Enemy**\n**{enemy['nama']}** • {enemy['element']}\n"
                f"❤️ {enemy_hp}/{enemy['hp']} • {round(100*enemy_hp/enemy['hp'])}%\n{bar(enemy_hp, enemy['hp'])}\n"
                f"⚔️ {enemy['atk']} 🛡️ {enemy['def']} 💨 {enemy['spd']}\n\n"
                f"**Round {i}**\n" + "\n".join(semua_log[:i][-6:])
            )
            live = make_embed(f"⚔️ Floor {player['floor']} • Level {player['level']}/30 — LIVE", teks_live)
            live.set_image(url="attachment://vs.png")
            await interaction.edit_original_response(embed=live, attachments=[await buat_vs(mine, enemy)], view=None)
            await asyncio.sleep(1.2)
        embed = make_embed("⚔️ Hasil Battle", hasil + "\n\n" + "\n".join(semua_log[-8:]))
        embed.set_footer(text=f"Floor {player['floor']} • {player['name']}")
        embed.set_image(url="attachment://vs.png")
        self.clear_items()
        await interaction.edit_original_response(embed=embed, attachments=[await buat_vs(mine, enemy)], view=self)
    @discord.ui.button(label="Reroll (50 ✨)", emoji="🎟️", style=discord.ButtonStyle.secondary)
    async def reroll(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.cek_pemilik(interaction):
            return
        player = get_player(self.guild_id, self.owner_id)
        if player["coin"] < 50:
            return await interaction.response.send_message("❌ Magicule kurang buat reroll (butuh 50).", ephemeral=True)
        player["coin"] -= 50
        save_player(self.guild_id, self.owner_id, player)
        self.buat_lawan()
        await interaction.response.edit_message(embed=self.embed_preview(), view=self)

    @discord.ui.button(label="Cancel", emoji="✖️", style=discord.ButtonStyle.danger)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.cek_pemilik(interaction):
            return
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(embed=make_embed("🏰 Battle Tower", "Dibatalkan. Sampai jumpa di Tempest 🌙"), view=self)
        self.stop()

@tree.command(name="tower", description="Battle Tower: lawan musuh, naik floor")
@app_commands.describe(mode="Solo 1 kartu atau Tim 3 kartu")
@app_commands.choices(mode=[
    app_commands.Choice(name="solo - 1 kartu terkuat", value="solo"),
    app_commands.Choice(name="tim - 3 kartu terkuat", value="tim"),
])
async def tower(interaction: discord.Interaction, mode: app_commands.Choice[str] = None):
    mode_value = mode.value if mode else "solo"
    player = get_player(interaction.guild_id, interaction.user.id)
    butuh = 1 if mode_value == "solo" else 3
    if len(player["cards"]) < butuh:
        return await interaction.response.send_message(f"❌ Butuh minimal {butuh} kartu. Summon dulu pakai `/summon`!", ephemeral=True)
    view = TowerView(interaction.user.id, interaction.guild_id, mode_value)
    await interaction.response.send_message(embed=view.embed_preview(), view=view)

# ===== EXCHANGE EXCLUSIVE =====
class ExchangeSelect(discord.ui.Select):
    def __init__(self, owner_id, guild_id, pilihan):
        self.owner_id, self.guild_id, self.pilihan = owner_id, guild_id, pilihan
        options = [discord.SelectOption(label=c["nama"], value=str(i), emoji="🩷") for i, c in enumerate(pilihan[:25])]
        super().__init__(placeholder="Pilih kartu Exclusive (2 token)...", options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message("❌ Ini menu punya orang lain, ketik `/exchange` sendiri ya.", ephemeral=True)
        player = get_player(self.guild_id, self.owner_id)
        if player["token"] < 2:
            return await interaction.response.send_message(f"❌ Token kurang! Punya **{player['token']}**, butuh 2.", ephemeral=True)
        kartu = make_card(self.pilihan[int(self.values[0])])
        player["token"] -= 2
        player["cards"].append(kartu)
        save_player(self.guild_id, self.owner_id, player)
        embed = make_embed(f"🩷 {kartu['nama']} Exclusive!",
                           f"**Exclusive** • {kartu['condition']} • {kartu['element']}\n"
                           f"❤️ {kartu['hp']}  ⚔️ {kartu['atk']}  🛡️ {kartu['def']}  💨 {kartu['spd']}\n\n"
                           f"Sisa token: **{player['token']}** 🩷", RARITY_INFO["Exclusive"]["color"])
        file = attach_card(embed, kartu)
        await interaction.response.edit_message(embed=embed, attachments=[file] if file else [], view=None)

class ExchangeView(discord.ui.View):
    def __init__(self, owner_id, guild_id, pilihan):
        super().__init__(timeout=180)
        self.add_item(ExchangeSelect(owner_id, guild_id, pilihan))

@tree.command(name="exchange", description="Tukar 2 Exclusive Token jadi kartu Exclusive pilihanmu")
async def exchange(interaction: discord.Interaction):
    player = get_player(interaction.guild_id, interaction.user.id)
    pilihan = [c for c in scan_cards() if c["rarity"] == "Exclusive"]
    if not pilihan:
        return await interaction.response.send_message("❌ Belum ada kartu Exclusive. Staff harus upload gambar ke folder `cards/exclusive/` dulu.", ephemeral=True)
    embed = make_embed("🩷 Exclusive Exchange",
                       f"Token kamu: **{player['token']}** 🩷\nHarga: **2 token** per kartu\n"
                       f"Token dapet tiap 40x menang battle ({player['menang'] % 40}/40)\n\nPilih karakternya di bawah 👇",
                       RARITY_INFO["Exclusive"]["color"])
    await interaction.response.send_message(embed=embed, view=ExchangeView(interaction.user.id, interaction.guild_id, pilihan))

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
    music_queues[ctx.guild.id] = []; music_now.pop(ctx.guild.id, None)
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

for f, d in [(CONFIG_FILE, {}), (GLOBALBAN_FILE, []), (LEVEL_FILE, {}), (PREFIX_FILE, {}), (GAME_FILE, {}), (ELEMENTS_FILE, {})]:
    if not os.path.exists(f):
        save_json(f, d)

import traceback

@tree.error
async def on_tree_error(interaction, error):
    traceback.print_exception(type(error), error, error.__traceback__)
    
bot.run(TOKEN)
