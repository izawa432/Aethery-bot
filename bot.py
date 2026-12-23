import discord
from discord.ext import commands
from discord import app_commands
import os

# ===== SETTING - GANTI SESUAI SERVER KAMU =====
TOKEN = os.getenv("DISCORD_TOKEN") # Jangan tulis token langsung di sini!
GUILD_ID = 1521905161839054858 # Klik kanan server Discord > Copy Server ID
CHANNEL_WELCOME = 1524401342137892964 # ID channel #welcome
CHANNEL_WHITELIST = 1524610162537529467 # ID channel #whitelist
CHANNEL_TICKET_LOG = 1545042546747510836 # ID channel #ticket-log
ROLE_MEMBER = 1524252137284960256 # ID Role Member / Warga
ROLE_STAFF = 1525865453065474098 # ID Role Staff
# ===============================================

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

# ===== EVENT: BOT NYALA =====
@bot.event
async def on_ready():
    print(f"✅ Bot {bot.user} ON! - AetheryMC")
    try:
        synced = await tree.sync()
        print(f"✅ {len(synced)} slash command tersinkron!")
    except Exception as e:
        print(e)

# ===== EVENT: MEMBER BARU JOIN =====
@bot.event
async def on_member_join(member):
    channel = bot.get_channel(CHANNEL_WELCOME)
    if channel:
        embed = discord.Embed(
            title="👋 SELAMAT DATANG DI AETHERYMC!",
            description=f"Halo {member.mention}! Selamat datang di Kota Aethery!\n\n**Cara Join:**\n1. Baca #rules\n2. Isi `/whitelist` di #whitelist\n3. Tunggu interview dari Staff\n\nSelamat RP! 🏙️",
            color=0xa855f7
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        await channel.send(embed=embed)
    
    # Auto DM
    try:
        await member.send(f"Halo {member.name}! Selamat datang di AetheryMC! Ketik `/whitelist` di server untuk daftar whitelist ya!")
    except:
        pass

# ===== COMMAND: /whitelist =====
class WhitelistModal(discord.ui.Modal, title="📋 Form Whitelist AetheryMC"):
    discord_user = discord.ui.TextInput(label="Username Discord", placeholder="contoh: blaze_123", required=True)
    gamertag = discord.ui.TextInput(label="Gamertag Minecraft", placeholder="contoh: BlazeMC_", required=True)
    char_name = discord.ui.TextInput(label="Nama Character", placeholder="contoh: Alex Carter", required=True)
    job = discord.ui.TextInput(label="Pekerjaan", placeholder="Polisi / Dokter / Mafia / Warga, dll", required=True)

    async def on_submit(self, interaction: discord.Interaction):
        embed = discord.Embed(title="📋 PENDAFTARAN WHITELIST BARU", color=0xa855f7)
        embed.add_field(name="👤 Username Discord", value=self.discord_user.value, inline=False)
        embed.add_field(name="🎮 Gamertag", value=self.gamertag.value, inline=False)
        embed.add_field(name="🎭 Nama Character", value=self.char_name.value, inline=False)
        embed.add_field(name="💼 Pekerjaan", value=self.job.value, inline=False)
        embed.add_field(name="👤 Pendaftar", value=interaction.user.mention, inline=False)
        embed.set_footer(text="AetheryMC • Mohon review ya min!")

        channel = bot.get_channel(CHANNEL_WHITELIST)
        if channel:
            msg = await channel.send(content="<@&{}> Ada pendaftaran baru!".format(ROLE_STAFF), embed=embed)
            # Auto tambah reaction buat ACC / Tolak
            await msg.add_reaction("✅")
            await msg.add_reaction("❌")

        await interaction.response.send_message("✅ Format kamu udah terkirim ke #whitelist! Tunggu Staff interview ya!", ephemeral=True)

@tree.command(name="whitelist", description="Isi form pendaftaran whitelist AetheryMC")
async def whitelist(interaction: discord.Interaction):
    await interaction.response.send_modal(WhitelistModal())

# ===== COMMAND: /ticket =====
@tree.command(name="ticket", description="Bikin ticket untuk lapor / tanya staff")
@app_commands.describe(alasan="Kenapa kamu bikin ticket?")
async def ticket(interaction: discord.Interaction, alasan: str):
    guild = interaction.guild
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(read_messages=False),
        interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
        guild.get_role(ROLE_STAFF): discord.PermissionOverwrite(read_messages=True, send_messages=True)
    }
    channel = await guild.create_text_channel(f"ticket-{interaction.user.name}", overwrites=overwrites)
    embed = discord.Embed(title="🎫 Ticket Baru", description=f"**Dari:** {interaction.user.mention}\n**Alasan:** {alasan}\n\nStaff akan segera merespon!", color=0x5865F2)
    await channel.send(content=f"<@&{ROLE_STAFF}>", embed=embed)
    await interaction.response.send_message(f"✅ Ticket dibuat! Silahkan ke {channel.mention}", ephemeral=True)

# ===== COMMAND: /rules =====
@tree.command(name="rules", description="Lihat rules AetheryMC")
async def rules(interaction: discord.Interaction):
    embed = discord.Embed(title="📜 RULES AETHERYMC", color=0xe74c3c)
    embed.description = (
        "1. **No RDM / VDM** - Dilarang bunuh / nabrak tanpa alasan RP\n"
        "2. **No Metagaming** - Dilarang pakai info OOC untuk IC\n"
        "3. **No Powergaming** - Jangan maksa menang terus\n"
        "4. **No Fail RP** - Bertindak sesuai karakter\n"
        "5. **Value Your Life** - Kalau ditodong, jangan sok jago!\n"
        "6. **Dilarang Toxic OOC**\n"
        "7. **Dilarang Cheat / Hack** = Ban Permanen\n"
        "8. **Dilarang SARA, Rasis, Pelecehan**\n"
        "9. **Dilarang Spam & Promosi server lain**"
    )
    await interaction.response.send_message(embed=embed)

# ===== COMMAND: /ip =====
@tree.command(name="ip", description="Lihat IP server AetheryMC")
async def ip(interaction: discord.Interaction):
    embed = discord.Embed(title="🎮 AETHERYMC - INFO SERVER", color=0x2ecc71)
    embed.add_field(name="📋 IP Server", value="SEGERA HADIR", inline=False)
    embed.add_field(name="📦 Versi", value="Java & Bedrock", inline=False)
    embed.add_field(name="🏙️ Kota", value="Aethery", inline=False)
    embed.add_field(name="🛡️ Whitelist", value="Wajib! Isi `/whitelist` dulu", inline=False)
    await interaction.response.send_message(embed=embed)

# ===== COMMAND: !acc (Buat Staff) =====
@bot.command()
@commands.has_role(ROLE_STAFF)
async def acc(ctx, member: discord.Member):
    role = ctx.guild.get_role(ROLE_MEMBER)
    if role:
        await member.add_roles(role)
    await ctx.send(f"✅ {member.mention} **DITERIMA!** Selamat datang di Kota Aethery! Silahkan masuk server!")

@bot.command()
@commands.has_role(ROLE_STAFF)
async def tolak(ctx, member: discord.Member, *, alasan="Tidak memenuhi syarat"):
    await ctx.send(f"❌ {member.mention} **DITOLAK.** Alasan: {alasan}")
    try:
        await member.send(f"Maaf, whitelist kamu di AetheryMC ditolak. Alasan: {alasan}")
    except:
        pass

bot.run(TOKEN)