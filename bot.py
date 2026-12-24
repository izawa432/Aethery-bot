import discord
from discord.ext import commands
from discord import app_commands
import os
import json
import datetime

TOKEN = os.getenv("DISCORD_TOKEN")
OWNER_IDS = [1514524347715555348]

CONFIG_FILE = "guilds.json"
SALDO_FILE = "saldo.json"
GLOBALBAN_FILE = "globalban.json"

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

def load_saldo(): return load_json(SALDO_FILE, {})
def save_saldo(data): save_json(SALDO_FILE, data)

def get_saldo(guild_id, user_id):
    data = load_saldo()
    key = f"{guild_id}_{user_id}"
    if key not in data:
        data[key] = 1000
        save_saldo(data)
    return data[key]

def set_saldo(guild_id, user_id, amount):
    data = load_saldo()
    data[f"{guild_id}_{user_id}"] = max(0, amount)
    save_saldo(data)
    return data[f"{guild_id}_{user_id}"]

def is_staff(interaction: discord.Interaction):
    if interaction.user.id in OWNER_IDS: return True
    if interaction.guild and interaction.user.id == interaction.guild.owner_id: return True
    if interaction.user.guild_permissions.administrator: return True
    cfg = get_guild_config(interaction.guild_id)
    if not cfg.get("staff_role"): return False
    role = interaction.guild.get_role(int(cfg["staff_role"]))
    return role in interaction.user.roles if role else False

def add_footer(embed):
    embed.set_footer(text="made by Izawa • Aethery MC")
    embed.timestamp = discord.utils.utcnow()
    return embed

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

@bot.event
async def on_ready():
    print(f"✅ Bot {bot.user} ON!")
    try:
        synced = await tree.sync()
        print(f"✅ {len(synced)} slash command tersinkron!")
    except Exception as e:
        print(e)

# ===== GLOBAL CHAT REALTIME =====
webhook_cache = {}

async def get_webhook(channel):
    if channel.id in webhook_cache:
        return webhook_cache[channel.id]
    webhooks = await channel.webhooks()
    for wh in webhooks:
        if wh.user == bot.user:
            webhook_cache[channel.id] = wh
            return wh
    wh = await channel.create_webhook(name="Aethery Global")
    webhook_cache[channel.id] = wh
    return wh

@bot.event
async def on_message(message):
    if message.author.bot or message.webhook_id:
        return
    if not message.guild:
        return

    cfg = get_guild_config(message.guild.id)
    if not cfg.get("global_channel"):
        await bot.process_commands(message)
        return
    if message.channel.id != int(cfg["global_channel"]):
        await bot.process_commands(message)
        return

    # Cek global ban
    banned = load_json(GLOBALBAN_FILE, [])
    if message.author.id in banned:
        try:
            await message.delete()
            await message.author.send("❌ Kamu di-globalban, gak bisa chat di Global Chat.")
        except:
            pass
        return

    if not message.content and not message.attachments:
        return

    # Kirim ke semua server lain yang punya global_channel
    all_cfg = load_config()
    for guild_id_str, gcfg in all_cfg.items():
        if guild_id_str == str(message.guild.id):
            continue
        if not gcfg.get("global_channel"):
            continue
        channel = bot.get_channel(int(gcfg["global_channel"]))
        if not channel:
            continue
        try:
            webhook = await get_webhook(channel)
            content = message.content
            # Tambahin link gambar kalau ada attachment
            if message.attachments:
                links = "\n".join([a.url for a in message.attachments])
                content = f"{content}\n{links}" if content else links
            await webhook.send(
                content=content[:2000],
                username=f"{message.author.display_name} • {message.guild.name}",
                avatar_url=message.author.display_avatar.url,
                allowed_mentions=discord.AllowedMentions.none()
            )
        except Exception as e:
            print(f"Global chat error ke {guild_id_str}: {e}")

    await bot.process_commands(message)

@tree.command(name="setupglobal", description="Sambungin channel ini ke Global Chat semua server (Admin Only)")
@app_commands.describe(channel="Channel buat Global Chat, contoh: #global-chat")
@app_commands.checks.has_permissions(administrator=True)
async def setupglobal(interaction: discord.Interaction, channel: discord.TextChannel):
    # Cek permission bot
    perms = channel.permissions_for(interaction.guild.me)
    if not perms.manage_webhooks or not perms.send_messages:
        await interaction.response.send_message("❌ Bot butuh permission **Manage Webhooks** dan **Send Messages** di channel itu! Naikin role bot / kasih permission-nya dulu.", ephemeral=True)
        return
    data = load_config()
    gid = str(interaction.guild_id)
    if gid not in data:
        data[gid] = {}
    data[gid]["global_channel"] = str(channel.id)
    save_config(data)

    total = sum(1 for v in data.values() if v.get("global_channel"))
    embed = discord.Embed(title="🌐 GLOBAL CHAT AKTIF!", description=f"Channel {channel.mention} sekarang nyambung ke **{total} server** secara realtime!\n\nChat di sini bakal muncul di semua server partner, dan sebaliknya.", color=0x2ecc71)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)
    await channel.send("🌐 **Server ini baru aja nyambung ke Aethery Global Chat!** Halo semuanya 👋")

@tree.command(name="removeglobal", description="Putusin server ini dari Global Chat (Admin Only)")
@app_commands.checks.has_permissions(administrator=True)
async def removeglobal(interaction: discord.Interaction):
    data = load_config()
    gid = str(interaction.guild_id)
    if gid in data and "global_channel" in data[gid]:
        del data[gid]["global_channel"]
        save_config(data)
        await interaction.response.send_message("✅ Server ini udah diputus dari Global Chat.", ephemeral=True)
    else:
        await interaction.response.send_message("❌ Server ini emang belum nyambung ke Global Chat.", ephemeral=True)

@tree.command(name="globalinfo", description="Lihat server mana aja yang nyambung Global Chat")
async def globalinfo(interaction: discord.Interaction):
    data = load_config()
    lines = []
    for gid, cfg in data.items():
        if cfg.get("global_channel"):
            guild = bot.get_guild(int(gid))
            if guild:
                mark = " 👈 server ini" if gid == str(interaction.guild_id) else ""
                lines.append(f"🌐 **{guild.name}** ({guild.member_count} member){mark}")
    embed = discord.Embed(title="🌐 AETHERY GLOBAL NETWORK", description="\n".join(lines) if lines else "Belum ada server yang nyambung. Ketik `/setupglobal` dulu!", color=0xa855f7)
    embed.add_field(name="Total Server Nyambung", value=f"{len(lines)} server", inline=False)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)

@tree.command(name="globalban", description="Ban orang dari Global Chat di semua server (Staff Only)")
@app_commands.describe(user_id="ID Discord orangnya, contoh: 123456789", alasan="Alasan")
async def globalban(interaction: discord.Interaction, user_id: str, alasan: str = "Toxic di Global Chat"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    try:
        uid = int(user_id)
    except:
        await interaction.response.send_message("❌ ID-nya salah, harus angka.", ephemeral=True)
        return
    banned = load_json(GLOBALBAN_FILE, [])
    if uid not in banned:
        banned.append(uid)
        save_json(GLOBALBAN_FILE, banned)
    await interaction.response.send_message(f"🔨 User `{uid}` di-globalban. Alasan: {alasan}")

@tree.command(name="globalunban", description="Cabut globalban (Staff Only)")
@app_commands.describe(user_id="ID Discord orangnya")
async def globalunban(interaction: discord.Interaction, user_id: str):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    banned = load_json(GLOBALBAN_FILE, [])
    uid = int(user_id)
    if uid in banned:
        banned.remove(uid)
        save_json(GLOBALBAN_FILE, banned)
    await interaction.response.send_message(f"✅ Globalban `{uid}` dicabut.")

@tree.command(name="announce", description="Kirim pengumuman ke Global Chat semua server (Staff Only)")
@app_commands.describe(judul="Judul pengumuman", isi="Isi pengumuman")
async def announce(interaction: discord.Interaction, judul: str, isi: str):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    embed = discord.Embed(title=f"📢 {judul}", description=isi, color=0xf1c40f)
    embed.add_field(name="Dari Server", value=interaction.guild.name, inline=True)
    embed.add_field(name="Oleh", value=interaction.user.display_name, inline=True)
    add_footer(embed)
    data = load_config()
    terkirim = 0
    for gid, cfg in data.items():
        if cfg.get("global_channel"):
            ch = bot.get_channel(int(cfg["global_channel"]))
            if ch:
                try:
                    await ch.send(embed=embed)
                    terkirim += 1
                except:
                    pass
    await interaction.response.send_message(f"✅ Pengumuman terkirim ke **{terkirim} server**!", ephemeral=True)

# ===== WELCOME =====
@bot.event
async def on_member_join(member):
    cfg = get_guild_config(member.guild.id)
    if not cfg.get("welcome_channel"):
        return
    channel = bot.get_channel(int(cfg["welcome_channel"]))
    if channel:
        embed = discord.Embed(title=f"👋 SELAMAT DATANG DI {member.guild.name}!", description=f"Halo {member.mention}! Selamat datang!\n\n1. Baca #rules\n2. Isi `/whitelist`\n3. Tunggu interview Staff", color=0xa855f7)
        embed.set_thumbnail(url=member.display_avatar.url)
        add_footer(embed)
        await channel.send(embed=embed)
    try:
        await member.send(f"Halo {member.name}! Selamat datang di {member.guild.name}! Ketik `/whitelist` untuk daftar ya!")
    except:
        pass

@tree.command(name="setup", description="Setting bot untuk server ini (Admin Only)")
@app_commands.describe(welcome="Channel welcome", whitelist="Channel whitelist", staff_role="Role Staff / Moderator", member_role="Role Member kalau di-ACC")
@app_commands.checks.has_permissions(administrator=True)
async def setup(interaction: discord.Interaction, welcome: discord.TextChannel, whitelist: discord.TextChannel, staff_role: discord.Role, member_role: discord.Role):
    data = load_config()
    gid = str(interaction.guild_id)
    old_global = data.get(gid, {}).get("global_channel")
    data[gid] = {"welcome_channel": str(welcome.id), "whitelist_channel": str(whitelist.id), "staff_role": str(staff_role.id), "member_role": str(member_role.id)}
    if old_global:
        data[gid]["global_channel"] = old_global
    save_config(data)
    embed = discord.Embed(title="✅ SETUP BERHASIL!", description=f"Bot udah di-setting untuk **{interaction.guild.name}**", color=0x2ecc71)
    embed.add_field(name="📢 Welcome", value=welcome.mention, inline=False)
    embed.add_field(name="📋 Whitelist", value=whitelist.mention, inline=False)
    embed.add_field(name="🛡️ Staff Role", value=staff_role.mention, inline=False)
    embed.add_field(name="👤 Member Role", value=member_role.mention, inline=False)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)

class WhitelistModal(discord.ui.Modal, title="📋 Form Whitelist"):
    discord_user = discord.ui.TextInput(label="Username Discord", placeholder="contoh: blaze_123", required=True)
    gamertag = discord.ui.TextInput(label="Gamertag Minecraft", placeholder="contoh: BlazeMC_", required=True)
    char_name = discord.ui.TextInput(label="Nama Character", placeholder="contoh: Alex Carter", required=True)
    job = discord.ui.TextInput(label="Pekerjaan", placeholder="Polisi / Dokter / Mafia / Warga", required=True)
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
        add_footer(embed)
        channel = bot.get_channel(int(cfg["whitelist_channel"]))
        if channel:
            msg = await channel.send(content=f"<@&{cfg['staff_role']}> Ada pendaftaran baru!", embed=embed)
            await msg.add_reaction("✅"); await msg.add_reaction("❌")
        await interaction.response.send_message("✅ Format kamu udah terkirim ke Staff! Tunggu interview ya!", ephemeral=True)

@tree.command(name="whitelist", description="Isi form pendaftaran whitelist")
async def whitelist(interaction: discord.Interaction):
    await interaction.response.send_modal(WhitelistModal())

@tree.command(name="ticket", description="Bikin ticket untuk lapor / tanya staff")
@app_commands.describe(alasan="Kenapa kamu bikin ticket?")
async def ticket(interaction: discord.Interaction, alasan: str):
    cfg = get_guild_config(interaction.guild_id)
    guild = interaction.guild
    staff_role = guild.get_role(int(cfg["staff_role"])) if cfg.get("staff_role") else None
    overwrites = {guild.default_role: discord.PermissionOverwrite(read_messages=False), interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True)}
    if staff_role:
        overwrites[staff_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
    channel = await guild.create_text_channel(f"ticket-{interaction.user.name}", overwrites=overwrites)
    embed = discord.Embed(title="🎫 Ticket Baru", description=f"**Dari:** {interaction.user.mention}\n**Alasan:** {alasan}", color=0x5865F2)
    add_footer(embed)
    await channel.send(content=f"<@&{cfg['staff_role']}>" if cfg.get("staff_role") else "", embed=embed)
    await interaction.response.send_message(f"✅ Ticket dibuat! Ke {channel.mention}", ephemeral=True)

@tree.command(name="rules", description="Lihat rules server")
async def rules(interaction: discord.Interaction):
    embed = discord.Embed(title=f"📜 RULES {interaction.guild.name}", description="1. **No RDM / VDM**\n2. **No Metagaming**\n3. **No Powergaming**\n4. **No Fail RP**\n5. **Value Your Life**\n6. **Dilarang Toxic OOC**\n7. **Dilarang Cheat** = Ban\n8. **Dilarang SARA**\n9. **Dilarang Spam**", color=0xe74c3c)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)

@tree.command(name="ip", description="Lihat IP server")
async def ip(interaction: discord.Interaction):
    embed = discord.Embed(title=f"🎮 {interaction.guild.name} - INFO SERVER", color=0x2ecc71)
    embed.add_field(name="📋 IP Server", value="SEGERA HADIR / Tanya Staff", inline=False)
    embed.add_field(name="🛡️ Whitelist", value="Wajib! Isi `/whitelist` dulu", inline=False)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)

@tree.command(name="help", description="Lihat semua command bot")
async def help_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="🤖 BOT - LIST COMMAND", description="Ini semua command yang bisa kamu pakai:", color=0xa855f7)

    embed.add_field(name="👤 Member", value=(
        "`/whitelist` - Isi form pendaftaran RP\n"
        "`/ticket` - Bikin ticket buat tanya / lapor ke Staff\n"
        "`/lapor` - Lapor player yang melanggar rules\n"
        "`/saldo` - Cek uang RP kamu\n"
        "`/daily` - Ambil uang harian gratis +Rp 500\n"
        "`/transfer` - Transfer uang RP ke member lain\n"
        "`/leaderboard` - Lihat Top 10 orang terkaya\n"
        "`/userinfo` - Lihat info member\n"
        "`/serverinfo` - Lihat info server ini\n"
        "`/rules` - Lihat rules server\n"
        "`/ip` - Lihat IP server Minecraft\n"
        "`/globalinfo` - Lihat server yang nyambung Global Chat\n"
        "`/help` - Lihat list command ini"
    ), inline=False)

    embed.add_field(name="🌐 Global Chat", value=(
        "Chat aja di channel `#global-chat`, otomatis nyambung realtime ke semua server partner!"
    ), inline=False)

    embed.add_field(name="🛡️ Staff / Moderator", value=(
        "`/acc` - Terima whitelist member\n"
        "`/tolak` - Tolak whitelist member\n"
        "`/mute` - Mute member yang melanggar\n"
        "`/kick` - Kick member dari server\n"
        "`/ban` - Ban member dari server\n"
        "`/clear` - Hapus banyak chat sekaligus\n"
        "`/addsaldo` - Tambahin saldo RP member\n"
        "`/kurangsaldo` - Kurangin saldo RP member\n"
        "`/setsaldo` - Set saldo member jadi angka tertentu\n"
        "`/announce` - Kirim pengumuman ke semua server\n"
        "`/globalban` - Ban orang dari Global Chat\n"
        "`/globalunban` - Cabut globalban"
    ), inline=False)

    embed.add_field(name="👑 Admin / Owner", value=(
        "`/setup` - Setting welcome, whitelist, dan role Staff\n"
        "`/setupglobal` - Sambungin channel ke Global Chat\n"
        "`/removeglobal` - Putusin server dari Global Chat"
    ), inline=False)

    add_footer(embed)
    await interaction.response.send_message(embed=embed)

@tree.command(name="userinfo", description="Lihat info member")
async def userinfo(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    embed = discord.Embed(title=f"👤 Info - {member.display_name}", color=0x5865F2)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="Username", value=member.name, inline=True)
    embed.add_field(name="ID", value=member.id, inline=True)
    embed.add_field(name="Role", value=", ".join([r.mention for r in member.roles[1:]]) or "Tidak ada", inline=False)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)

@tree.command(name="serverinfo", description="Lihat info server ini")
async def serverinfo(interaction: discord.Interaction):
    g = interaction.guild
    embed = discord.Embed(title=f"🏙️ {g.name}", color=0x2ecc71)
    if g.icon: embed.set_thumbnail(url=g.icon.url)
    embed.add_field(name="👑 Owner", value=f"<@{g.owner_id}>", inline=True)
    embed.add_field(name="👥 Member", value=f"{g.member_count} orang", inline=True)
    embed.add_field(name="📅 Dibuat", value=g.created_at.strftime("%d %b %Y"), inline=True)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)

@tree.command(name="lapor", description="Lapor player yang melanggar")
async def lapor(interaction: discord.Interaction, target: discord.Member, alasan: str, bukti: str = "Tidak ada"):
    cfg = get_guild_config(interaction.guild_id)
    embed = discord.Embed(title="🚨 LAPORAN BARU", color=0xe74c3c)
    embed.add_field(name="🎯 Dilaporkan", value=target.mention, inline=False)
    embed.add_field(name="👤 Pelapor", value=interaction.user.mention, inline=False)
    embed.add_field(name="📝 Alasan", value=alasan, inline=False)
    embed.add_field(name="📸 Bukti", value=bukti, inline=False)
    add_footer(embed)
    channel = bot.get_channel(int(cfg["whitelist_channel"])) if cfg.get("whitelist_channel") else None
    if channel:
        await channel.send(content=f"<@&{cfg.get('staff_role','')}> Ada laporan baru!" if cfg.get("staff_role") else "", embed=embed)
    await interaction.response.send_message("✅ Laporan udah terkirim ke Staff!", ephemeral=True)

@tree.command(name="saldo", description="Cek uang RP kamu")
async def saldo(interaction: discord.Interaction):
    uang = get_saldo(interaction.guild_id, interaction.user.id)
    embed = discord.Embed(title=f"💰 Saldo - {interaction.user.display_name}", description=f"**Rp {uang:,}**\n\nUang ini buat RP di Kota Aethery!", color=0xf1c40f)
    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    add_footer(embed)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@tree.command(name="daily", description="Ambil uang harian RP (+500)")
async def daily(interaction: discord.Interaction):
    baru = set_saldo(interaction.guild_id, interaction.user.id, get_saldo(interaction.guild_id, interaction.user.id) + 500)
    await interaction.response.send_message(f"🎁 +Rp 500! Saldo sekarang: **Rp {baru:,}**", ephemeral=True)

@tree.command(name="addsaldo", description="Nambah saldo RP member (Staff Only)")
async def addsaldo(interaction: discord.Interaction, member: discord.Member, jumlah: int):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True); return
    if jumlah <= 0:
        await interaction.response.send_message("❌ Jumlahnya harus lebih dari 0!", ephemeral=True); return
    lama = get_saldo(interaction.guild_id, member.id)
    baru = set_saldo(interaction.guild_id, member.id, lama + jumlah)
    embed = discord.Embed(title="💰 SALDO DITAMBAH!", color=0x2ecc71)
    embed.add_field(name="👤 Member", value=member.mention, inline=False)
    embed.add_field(name="➕ Ditambah", value=f"Rp {jumlah:,}", inline=True)
    embed.add_field(name="💰 Saldo Baru", value=f"Rp {baru:,}", inline=True)
    embed.add_field(name="👮 Oleh", value=interaction.user.mention, inline=False)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)

@tree.command(name="kurangsaldo", description="Ngurangin saldo RP member (Staff Only)")
async def kurangsaldo(interaction: discord.Interaction, member: discord.Member, jumlah: int):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True); return
    lama = get_saldo(interaction.guild_id, member.id)
    baru = set_saldo(interaction.guild_id, member.id, lama - jumlah)
    await interaction.response.send_message(f"📉 Saldo {member.mention} sekarang: **Rp {baru:,}**")

@tree.command(name="setsaldo", description="Setting saldo member (Staff Only)")
async def setsaldo(interaction: discord.Interaction, member: discord.Member, jumlah: int):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True); return
    baru = set_saldo(interaction.guild_id, member.id, jumlah)
    await interaction.response.send_message(f"⚙️ Saldo {member.mention} di-set jadi **Rp {baru:,}**")

@tree.command(name="transfer", description="Transfer uang RP ke member lain")
async def transfer(interaction: discord.Interaction, member: discord.Member, jumlah: int):
    if member.id == interaction.user.id or member.bot or jumlah <= 0:
        await interaction.response.send_message("❌ Transfer tidak valid!", ephemeral=True); return
    saya = get_saldo(interaction.guild_id, interaction.user.id)
    if saya < jumlah:
        await interaction.response.send_message(f"❌ Saldo kurang! Saldo kamu Rp {saya:,}", ephemeral=True); return
    tujuan = get_saldo(interaction.guild_id, member.id)
    set_saldo(interaction.guild_id, interaction.user.id, saya - jumlah)
    set_saldo(interaction.guild_id, member.id, tujuan + jumlah)
    embed = discord.Embed(title="💸 TRANSFER BERHASIL!", description=f"{interaction.user.mention} → {member.mention}\n**Rp {jumlah:,}**", color=0x2ecc71)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)

@tree.command(name="leaderboard", description="Top 10 orang terkaya")
async def leaderboard(interaction: discord.Interaction):
    data = load_saldo()
    prefix = f"{interaction.guild_id}_"
    lst = [(int(k.split("_")[1]), v) for k, v in data.items() if k.startswith(prefix)]
    if not lst:
        lst = [(interaction.user.id, get_saldo(interaction.guild_id, interaction.user.id))]
    lst.sort(key=lambda x: x[1], reverse=True)
    medals = ["🥇","🥈","🥉","4.","5.","6.","7.","8.","9.","10."]
    lines = []
    for i, (uid, uang) in enumerate(lst[:10]):
        m = interaction.guild.get_member(uid)
        lines.append(f"{medals[i]} **{m.display_name if m else uid}** - Rp {uang:,}" + (" 👈 KAMU" if uid==interaction.user.id else ""))
    embed = discord.Embed(title=f"🏆 LEADERBOARD - {interaction.guild.name}", description="\n".join(lines), color=0xf1c40f)
    add_footer(embed)
    await interaction.response.send_message(embed=embed)

@tree.command(name="acc", description="Terima whitelist (Staff Only)")
async def acc_slash(interaction: discord.Interaction, member: discord.Member):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True); return
    cfg = get_guild_config(interaction.guild_id)
    try:
        role = interaction.guild.get_role(int(cfg["member_role"])) if cfg.get("member_role") else None
        if role: await member.add_roles(role)
        await interaction.response.send_message(f"✅ {member.mention} **DITERIMA!**")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal! {e}", ephemeral=True)

@tree.command(name="tolak", description="Tolak whitelist (Staff Only)")
async def tolak_slash(interaction: discord.Interaction, member: discord.Member, alasan: str = "Tidak memenuhi syarat"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True); return
    await interaction.response.send_message(f"❌ {member.mention} **DITOLAK.** Alasan: {alasan}")

@tree.command(name="mute", description="Mute member (Staff Only)")
async def mute(interaction: discord.Interaction, member: discord.Member, menit: int = 10, alasan: str = "Melanggar rules"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True); return
    await member.timeout(datetime.timedelta(minutes=menit), reason=alasan)
    await interaction.response.send_message(f"🔇 {member.mention} di-mute {menit} menit.")

@tree.command(name="kick", description="Kick member (Staff Only)")
async def kick(interaction: discord.Interaction, member: discord.Member, alasan: str = "Melanggar rules"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True); return
    await member.kick(reason=alasan)
    await interaction.response.send_message(f"👢 {member.mention} di-kick.")

@tree.command(name="ban", description="Ban member (Staff Only)")
async def ban(interaction: discord.Interaction, member: discord.Member, alasan: str = "Melanggar rules berat"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True); return
    await member.ban(reason=alasan)
    await interaction.response.send_message(f"🔨 {member.mention} di-BAN.")

@tree.command(name="clear", description="Hapus chat (Staff Only)")
async def clear(interaction: discord.Interaction, jumlah: int = 10):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True); return
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=jumlah)
    await interaction.followup.send(f"🧹 Hapus {len(deleted)} pesan!", ephemeral=True)

@tree.error
async def on_tree_error(interaction: discord.Interaction, error):
    print(f"ERROR: {error}")
    if not interaction.response.is_done():
        try: await interaction.response.send_message(f"❌ Error: {error}", ephemeral=True)
        except: pass

for f, d in [(CONFIG_FILE, {}), (SALDO_FILE, {}), (GLOBALBAN_FILE, [])]:
    if not os.path.exists(f):
        save_json(f, d)

bot.run(TOKEN)
