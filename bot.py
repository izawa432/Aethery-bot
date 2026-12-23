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

bot.run(TOKEN)
