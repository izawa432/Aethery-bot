import discord
from discord.ext import commands
from discord import app_commands
import os
import json

TOKEN = os.getenv("DISCORD_TOKEN")

# ===== DATABASE SEDERHANA (Simpan setting per-server) =====
CONFIG_FILE = "guilds.json"

def load_config():
    if not os.path.exists(CONFIG_FILE):
        return {}
    try:
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_config(data):
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)

def get_guild_config(guild_id):
    data = load_config()
    return data.get(str(guild_id), {})

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

@bot.event
async def on_ready():
    print(f"✅ Bot {bot.user} ON! - Multi Server Mode")
    try:
        synced = await tree.sync()
        print(f"✅ {len(synced)} slash command tersinkron!")
    except Exception as e:
        print(e)

# ===== EVENT: MEMBER BARU JOIN (Dinamis) =====
@bot.event
async def on_member_join(member):
    cfg = get_guild_config(member.guild.id)
    # Kalau server belum setup, skip welcome
    if not cfg.get("welcome_channel"):
        return
    
    channel = bot.get_channel(int(cfg["welcome_channel"]))
    if channel:
        embed = discord.Embed(
            title=f"👋 SELAMAT DATANG DI {member.guild.name}!",
            description=f"Halo {member.mention}! Selamat datang!\n\n**Cara Join:**\n1. Baca #rules\n2. Isi `/whitelist` di channel whitelist\n3. Tunggu interview dari Staff",
            color=0xa855f7
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        await channel.send(embed=embed)
    try:
        await member.send(f"Halo {member.name}! Selamat datang di {member.guild.name}! Ketik `/whitelist` di server untuk daftar ya!")
    except:
        pass

# ===== COMMAND: /setup (WAJIB DIISI ADMIN TIAP SERVER) =====
@tree.command(name="setup", description="Setting bot untuk server ini (Admin Only)")
@app_commands.describe(
    welcome="Channel welcome",
    whitelist="Channel whitelist",
    staff_role="Role Staff",
    member_role="Role Member yang dikasih kalau di-ACC"
)
@app_commands.checks.has_permissions(administrator=True)
async def setup(interaction: discord.Interaction, welcome: discord.TextChannel, whitelist: discord.TextChannel, staff_role: discord.Role, member_role: discord.Role):
    data = load_config()
    data[str(interaction.guild_id)] = {
        "welcome_channel": str(welcome.id),
        "whitelist_channel": str(whitelist.id),
        "staff_role": str(staff_role.id),
        "member_role": str(member_role.id)
    }
    save_config(data)

    embed = discord.Embed(title="✅ SETUP BERHASIL!", description=f"Bot udah di-setting untuk server **{interaction.guild.name}**", color=0x2ecc71)
    embed.add_field(name="📢 Welcome", value=welcome.mention, inline=False)
    embed.add_field(name="📋 Whitelist", value=whitelist.mention, inline=False)
    embed.add_field(name="🛡️ Staff Role", value=staff_role.mention, inline=False)
    embed.add_field(name="👤 Member Role", value=member_role.mention, inline=False)
    await interaction.response.send_message(embed=embed)

# ===== COMMAND: /whitelist (Multi-Server) =====
class WhitelistModal(discord.ui.Modal, title="📋 Form Whitelist"):
    discord_user = discord.ui.TextInput(label="Username Discord", placeholder="contoh: blaze_123", required=True)
    gamertag = discord.ui.TextInput(label="Gamertag Minecraft", placeholder="contoh: BlazeMC_", required=True)
    char_name = discord.ui.TextInput(label="Nama Character", placeholder="contoh: Alex Carter", required=True)
    job = discord.ui.TextInput(label="Pekerjaan", placeholder="Polisi / Dokter / Mafia / Warga, dll", required=True)

    async def on_submit(self, interaction: discord.Interaction):
        cfg = get_guild_config(interaction.guild_id)
        if not cfg.get("whitelist_channel"):
            await interaction.response.send_message("❌ Server ini belum di-setup! Suruh Admin ketik `/setup` dulu!", ephemeral=True)
            return

        embed = discord.Embed(title=f"📋 PENDAFTARAN WHITELIST - {interaction.guild.name}", color=0xa855f7)
        embed.add_field(name="👤 Username Discord", value=self.discord_user.value, inline=False)
        embed.add_field(name="🎮 Gamertag", value=self.gamertag.value, inline=False)
        embed.add_field(name="🎭 Nama Character", value=self.char_name.value, inline=False)
        embed.add_field(name="💼 Pekerjaan", value=self.job.value, inline=False)
        embed.add_field(name="👤 Pendaftar", value=interaction.user.mention, inline=False)
        embed.set_footer(text=f"{interaction.guild.name} • Mohon review ya min!")

        channel = bot.get_channel(int(cfg["whitelist_channel"]))
        if channel:
            msg = await channel.send(content=f"<@&{cfg['staff_role']}> Ada pendaftaran baru!", embed=embed)
            await msg.add_reaction("✅")
            await msg.add_reaction("❌")

        await interaction.response.send_message("✅ Format kamu udah terkirim ke Staff! Tunggu interview ya!", ephemeral=True)

@tree.command(name="whitelist", description="Isi form pendaftaran whitelist")
async def whitelist(interaction: discord.Interaction):
    await interaction.response.send_modal(WhitelistModal())

# ===== COMMAND: /ticket =====
@tree.command(name="ticket", description="Bikin ticket untuk lapor / tanya staff")
@app_commands.describe(alasan="Kenapa kamu bikin ticket?")
async def ticket(interaction: discord.Interaction, alasan: str):
    cfg = get_guild_config(interaction.guild_id)
    guild = interaction.guild
    staff_role = guild.get_role(int(cfg["staff_role"])) if cfg.get("staff_role") else None

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(read_messages=False),
        interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
    }
    if staff_role:
        overwrites[staff_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)

    channel = await guild.create_text_channel(f"ticket-{interaction.user.name}", overwrites=overwrites)
    embed = discord.Embed(title="🎫 Ticket Baru", description=f"**Dari:** {interaction.user.mention}\n**Alasan:** {alasan}\n\nStaff akan segera merespon!", color=0x5865F2)
    mention = f"<@&{cfg['staff_role']}>" if cfg.get("staff_role") else ""
    await channel.send(content=mention, embed=embed)
    await interaction.response.send_message(f"✅ Ticket dibuat! Silahkan ke {channel.mention}", ephemeral=True)

# ===== COMMAND: /rules & /ip (Universal) =====
@tree.command(name="rules", description="Lihat rules server")
async def rules(interaction: discord.Interaction):
    embed = discord.Embed(title=f"📜 RULES {interaction.guild.name}", color=0xe74c3c)
    embed.description = (
        "1. **No RDM / VDM** - Dilarang bunuh / nabrak tanpa alasan RP\n"
        "2. **No Metagaming** - Dilarang pakai info OOC untuk IC\n"
        "3. **No Powergaming** - Jangan maksa menang terus\n"
        "4. **No Fail RP** - Bertindak sesuai karakter\n"
        "5. **Value Your Life**\n"
        "6. **Dilarang Toxic OOC**\n"
        "7. **Dilarang Cheat / Hack** = Ban Permanen\n"
        "8. **Dilarang SARA, Rasis, Pelecehan**\n"
        "9. **Dilarang Spam & Promosi server lain**"
    )
    await interaction.response.send_message(embed=embed)

@tree.command(name="ip", description="Lihat IP server")
async def ip(interaction: discord.Interaction):
    embed = discord.Embed(title=f"🎮 {interaction.guild.name} - INFO SERVER", color=0x2ecc71)
    embed.add_field(name="📋 IP Server", value="SEGERA HADIR / Tanya Staff", inline=False)
    embed.add_field(name="🛡️ Whitelist", value="Wajib! Isi `/whitelist` dulu", inline=False)
    await interaction.response.send_message(embed=embed)

# ===== COMMAND STAFF: !acc / !tolak (Dinamis) =====
@bot.command()
async def acc(ctx, member: discord.Member):
    cfg = get_guild_config(ctx.guild.id)
    if not cfg.get("staff_role"):
        await ctx.send("❌ Server belum di-setup! Admin ketik `/setup` dulu.")
        return
    staff_role = ctx.guild.get_role(int(cfg["staff_role"]))
    if staff_role not in ctx.author.roles and not ctx.author.guild_permissions.administrator:
        await ctx.send("❌ Kamu bukan Staff!")
        return
    member_role = ctx.guild.get_role(int(cfg["member_role"]))
    if member_role:
        await member.add_roles(member_role)
    await ctx.send(f"✅ {member.mention} **DITERIMA!** Selamat datang di {ctx.guild.name}!")

@bot.command()
async def tolak(ctx, member: discord.Member, *, alasan="Tidak memenuhi syarat"):
    cfg = get_guild_config(ctx.guild.id)
    if not cfg.get("staff_role"):
        return
    staff_role = ctx.guild.get_role(int(cfg["staff_role"]))
    if staff_role not in ctx.author.roles and not ctx.author.guild_permissions.administrator:
        await ctx.send("❌ Kamu bukan Staff!")
        return
    await ctx.send(f"❌ {member.mention} **DITOLAK.** Alasan: {alasan}")
    try:
        await member.send(f"Maaf, whitelist kamu di {ctx.guild.name} ditolak. Alasan: {alasan}")
    except:
        pass

# Biar file guilds.json ke-bikin otomatis
if not os.path.exists(CONFIG_FILE):
    save_config({})

# ===== ===== ===== COMMAND TAMBAHAN AETHERYMC ===== ===== =====
import random
import datetime

# Simpan saldo sederhana (per-server, per-user)
SALDO_FILE = "saldo.json"
def load_saldo():
    if not os.path.exists(SALDO_FILE):
        return {}
    try:
        with open(SALDO_FILE, "r") as f:
            return json.load(f)
    except:
        return {}
def save_saldo(data):
    with open(SALDO_FILE, "w") as f:
        json.dump(data, f, indent=4)

# ===== /help =====
@tree.command(name="help", description="Lihat semua command bot AetheryMC")
async def help_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="🤖 AETHERYMC BOT - LIST COMMAND", color=0xa855f7)
    embed.add_field(name="👤 Member", value="`/whitelist` - Daftar whitelist\n`/ticket` - Bikin ticket\n`/lapor` - Lapor player\n`/saldo` - Cek uang RP\n`/userinfo` - Info member\n`/serverinfo` - Info server\n`/rules` - Rules\n`/ip` - IP server", inline=False)
    embed.add_field(name="🛡️ Staff", value="`/acc` - Terima whitelist\n`/tolak` - Tolak whitelist\n`/mute` - Mute member\n`/kick` - Kick member\n`/ban` - Ban member\n`/clear` - Hapus chat\n`/setup` - Setting bot", inline=False)
    embed.set_footer(text="AetheryMC • Kota Aethery")
    await interaction.response.send_message(embed=embed)

# ===== /userinfo =====
@tree.command(name="userinfo", description="Lihat info member")
@app_commands.describe(member="Member yang mau dilihat (kosongin = diri sendiri)")
async def userinfo(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    embed = discord.Embed(title=f"👤 Info - {member.display_name}", color=0x5865F2)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="Username", value=f"{member.name}", inline=True)
    embed.add_field(name="ID", value=f"{member.id}", inline=True)
    embed.add_field(name="Join Server", value=member.joined_at.strftime("%d %b %Y") if member.joined_at else "-", inline=False)
    embed.add_field(name="Akun Dibuat", value=member.created_at.strftime("%d %b %Y") if member.created_at else "-", inline=False)
    embed.add_field(name="Role", value=", ".join([r.mention for r in member.roles[1:]]) or "Tidak ada", inline=False)
    await interaction.response.send_message(embed=embed)

# ===== /serverinfo =====
@tree.command(name="serverinfo", description="Lihat info server ini")
async def serverinfo(interaction: discord.Interaction):
    g = interaction.guild
    embed = discord.Embed(title=f"🏙️ {g.name}", color=0x2ecc71)
    if g.icon:
        embed.set_thumbnail(url=g.icon.url)
    embed.add_field(name="👑 Owner", value=f"<@{g.owner_id}>", inline=True)
    embed.add_field(name="👥 Member", value=f"{g.member_count} orang", inline=True)
    embed.add_field(name="📅 Dibuat", value=g.created_at.strftime("%d %b %Y"), inline=True)
    embed.add_field(name="💬 Channel", value=f"{len(g.channels)} channel", inline=True)
    embed.add_field(name="🎭 Role", value=f"{len(g.roles)} role", inline=True)
    embed.add_field(name="😀 Emoji", value=f"{len(g.emojis)} emoji", inline=True)
    await interaction.response.send_message(embed=embed)

# ===== /lapor =====
@tree.command(name="lapor", description="Lapor player yang melanggar")
@app_commands.describe(target="Siapa yang dilapor?", alasan="Alasan laporan", bukti="Link bukti / screenshot (opsional)")
async def lapor(interaction: discord.Interaction, target: discord.Member, alasan: str, bukti: str = "Tidak ada"):
    cfg = get_guild_config(interaction.guild_id)
    embed = discord.Embed(title="🚨 LAPORAN BARU", color=0xe74c3c)
    embed.add_field(name="🎯 Dilaporkan", value=target.mention, inline=False)
    embed.add_field(name="👤 Pelapor", value=interaction.user.mention, inline=False)
    embed.add_field(name="📝 Alasan", value=alasan, inline=False)
    embed.add_field(name="📸 Bukti", value=bukti, inline=False)
    embed.set_footer(text=f"Server: {interaction.guild.name}")

    # Kirim ke channel whitelist (dipakai juga buat log staff) atau ke DM staff
    channel = None
    if cfg.get("whitelist_channel"):
        channel = bot.get_channel(int(cfg["whitelist_channel"]))
    if channel:
        await channel.send(content=f"<@&{cfg.get('staff_role','')}> Ada laporan baru!" if cfg.get("staff_role") else "", embed=embed)
    await interaction.response.send_message("✅ Laporan kamu udah terkirim ke Staff! Makasih udah bantu jaga server!", ephemeral=True)

# ===== /saldo (Economy RP) =====
@tree.command(name="saldo", description="Cek uang RP kamu")
async def saldo(interaction: discord.Interaction):
    data = load_saldo()
    key = f"{interaction.guild_id}_{interaction.user.id}"
    uang = data.get(key, 1000) # Member baru dapet 1000 modal awal
    if key not in data:
        data[key] = 1000
        save_saldo(data)
    embed = discord.Embed(title=f"💰 Saldo - {interaction.user.display_name}", description=f"**Rp {uang:,}**\n\nUang ini buat RP di Kota Aethery!", color=0xf1c40f)
    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@tree.command(name="daily", description="Ambil uang harian RP (+500)")
async def daily(interaction: discord.Interaction):
    data = load_saldo()
    key = f"{interaction.guild_id}_{interaction.user.id}"
    uang = data.get(key, 1000) + 500
    data[key] = uang
    save_saldo(data)
    await interaction.response.send_message(f"🎁 Kamu dapet **+Rp 500**! Saldo sekarang: **Rp {uang:,}**", ephemeral=True)

# ===== STAFF: /mute /kick /ban /clear =====
def is_staff(interaction: discord.Interaction):
    cfg = get_guild_config(interaction.guild_id)
    if not cfg.get("staff_role"):
        return False
    staff_role = interaction.guild.get_role(int(cfg["staff_role"]))
    return staff_role in interaction.user.roles or interaction.user.guild_permissions.administrator

@tree.command(name="mute", description="Mute member (Staff Only)")
@app_commands.describe(member="Member yang di-mute", menit="Berapa menit? (default 10)", alasan="Alasan")
async def mute(interaction: discord.Interaction, member: discord.Member, menit: int = 10, alasan: str = "Melanggar rules"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    try:
        await member.timeout(datetime.timedelta(minutes=menit), reason=alasan)
        await interaction.response.send_message(f"🔇 {member.mention} di-mute {menit} menit. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal mute! {e} (Cek role bot harus di atas role member!)", ephemeral=True)

@tree.command(name="kick", description="Kick member (Staff Only)")
@app_commands.describe(member="Member yang di-kick", alasan="Alasan")
async def kick(interaction: discord.Interaction, member: discord.Member, alasan: str = "Melanggar rules"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    try:
        await member.kick(reason=alasan)
        await interaction.response.send_message(f"👢 {member.mention} di-kick. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal kick! {e}", ephemeral=True)

@tree.command(name="ban", description="Ban member (Staff Only)")
@app_commands.describe(member="Member yang di-ban", alasan="Alasan")
async def ban(interaction: discord.Interaction, member: discord.Member, alasan: str = "Melanggar rules berat"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    try:
        await member.ban(reason=alasan)
        await interaction.response.send_message(f"🔨 {member.mention} di-BAN permanen. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal ban! {e}", ephemeral=True)

@tree.command(name="clear", description="Hapus chat (Staff Only)")
@app_commands.describe(jumlah="Berapa pesan? (max 100)")
async def clear(interaction: discord.Interaction, jumlah: int = 10):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=jumlah)
    await interaction.followup.send(f"🧹 Berhasil hapus {len(deleted)} pesan!", ephemeral=True)
    
bot.run(TOKEN)
