import discord
from discord.ext import commands
from discord import app_commands
import os
import json
import datetime

TOKEN = os.getenv("DISCORD_TOKEN")

# ===== PEMBUAT BOT - IZAWA =====
OWNER_IDS = [1514524347715555348]  # Izawa

CONFIG_FILE = "guilds.json"
SALDO_FILE = "saldo.json"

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

def get_saldo(guild_id, user_id):
    data = load_saldo()
    key = f"{guild_id}_{user_id}"
    if key not in data:
        data[key] = 1000
        save_saldo(data)
    return data[key]

def set_saldo(guild_id, user_id, amount):
    data = load_saldo()
    key = f"{guild_id}_{user_id}"
    data[key] = max(0, amount)
    save_saldo(data)
    return data[key]

def is_staff(interaction: discord.Interaction):
    if interaction.user.id in OWNER_IDS:
        return True
    if interaction.user.id == interaction.guild.owner_id:
        return True
    if interaction.user.guild_permissions.administrator:
        return True
    cfg = get_guild_config(interaction.guild_id)
    if not cfg.get("staff_role"):
        return False
    staff_role = interaction.guild.get_role(int(cfg["staff_role"]))
    if staff_role and staff_role in interaction.user.roles:
        return True
    return False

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

@bot.event
async def on_member_join(member):
    cfg = get_guild_config(member.guild.id)
    if not cfg.get("welcome_channel"):
        return
    channel = bot.get_channel(int(cfg["welcome_channel"]))
    if channel:
        embed = discord.Embed(title=f"👋 SELAMAT DATANG DI {member.guild.name}!", description=f"Halo {member.mention}! Selamat datang!\n\n1. Baca #rules\n2. Isi `/whitelist`\n3. Tunggu interview Staff", color=0xa855f7)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text="made by Izawa • Aethery MC")
        await channel.send(embed=embed)
    try:
        await member.send(f"Halo {member.name}! Selamat datang di {member.guild.name}! Ketik `/whitelist` untuk daftar ya!")
    except:
        pass

@tree.command(name="setup", description="Setting bot untuk server ini (Admin Only)")
@app_commands.describe(welcome="Channel welcome", whitelist="Channel whitelist", staff_role="Role Staff", member_role="Role Member kalau di-ACC")
@app_commands.checks.has_permissions(administrator=True)
async def setup(interaction: discord.Interaction, welcome: discord.TextChannel, whitelist: discord.TextChannel, staff_role: discord.Role, member_role: discord.Role):
    data = load_config()
    data[str(interaction.guild_id)] = {"welcome_channel": str(welcome.id), "whitelist_channel": str(whitelist.id), "staff_role": str(staff_role.id), "member_role": str(member_role.id)}
    save_config(data)
    embed = discord.Embed(title="✅ SETUP BERHASIL!", description=f"Bot udah di-setting untuk **{interaction.guild.name}**", color=0x2ecc71)
    embed.add_field(name="📢 Welcome", value=welcome.mention, inline=False)
    embed.add_field(name="📋 Whitelist", value=whitelist.mention, inline=False)
    embed.add_field(name="🛡️ Staff Role", value=staff_role.mention, inline=False)
    embed.add_field(name="👤 Member Role", value=member_role.mention, inline=False)
    embed.set_footer(text="made by Izawa • Aethery MC")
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
        embed.set_footer(text="made by Izawa • Aethery MC")
        channel = bot.get_channel(int(cfg["whitelist_channel"]))
        if channel:
            msg = await channel.send(content=f"<@&{cfg['staff_role']}> Ada pendaftaran baru!", embed=embed)
            await msg.add_reaction("✅")
            await msg.add_reaction("❌")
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
    embed.set_footer(text="made by Izawa • Aethery MC")
    await channel.send(content=f"<@&{cfg['staff_role']}>" if cfg.get("staff_role") else "", embed=embed)
    await interaction.response.send_message(f"✅ Ticket dibuat! Ke {channel.mention}", ephemeral=True)

@tree.command(name="rules", description="Lihat rules server")
async def rules(interaction: discord.Interaction):
    embed = discord.Embed(title=f"📜 RULES {interaction.guild.name}", color=0xe74c3c)
    embed.description = "1. **No RDM / VDM**\n2. **No Metagaming**\n3. **No Powergaming**\n4. **No Fail RP**\n5. **Value Your Life**\n6. **Dilarang Toxic OOC**\n7. **Dilarang Cheat** = Ban\n8. **Dilarang SARA**\n9. **Dilarang Spam**"
    embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed)

@tree.command(name="ip", description="Lihat IP server")
async def ip(interaction: discord.Interaction):
    embed = discord.Embed(title=f"🎮 {interaction.guild.name} - INFO SERVER", color=0x2ecc71)
    embed.add_field(name="📋 IP Server", value="SEGERA HADIR / Tanya Staff", inline=False)
    embed.add_field(name="🛡️ Whitelist", value="Wajib! Isi `/whitelist` dulu", inline=False)
    embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed)

@tree.command(name="help", description="Lihat semua command bot")
async def help_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="🤖 BOT - LIST COMMAND", color=0xa855f7)
    embed.add_field(name="👤 Member", value="`/whitelist` `/ticket` `/lapor` `/saldo` `/daily` `/transfer` `/leaderboard` `/userinfo` `/serverinfo` `/rules` `/ip`", inline=False)
    embed.add_field(name="🛡️ Staff", value="`/acc` `/tolak` `/mute` `/kick` `/ban` `/clear` `/setup` `/addsaldo` `/kurangsaldo` `/setsaldo`", inline=False)
    embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed)

@tree.command(name="userinfo", description="Lihat info member")
@app_commands.describe(member="Member yang mau dilihat")
async def userinfo(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    embed = discord.Embed(title=f"👤 Info - {member.display_name}", color=0x5865F2)
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="Username", value=member.name, inline=True)
    embed.add_field(name="ID", value=member.id, inline=True)
    embed.add_field(name="Role", value=", ".join([r.mention for r in member.roles[1:]]) or "Tidak ada", inline=False)
    embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed)

@tree.command(name="serverinfo", description="Lihat info server ini")
async def serverinfo(interaction: discord.Interaction):
    g = interaction.guild
    embed = discord.Embed(title=f"🏙️ {g.name}", color=0x2ecc71)
    if g.icon:
        embed.set_thumbnail(url=g.icon.url)
    embed.add_field(name="👑 Owner", value=f"<@{g.owner_id}>", inline=True)
    embed.add_field(name="👥 Member", value=f"{g.member_count} orang", inline=True)
    embed.add_field(name="📅 Dibuat", value=g.created_at.strftime("%d %b %Y"), inline=True)
    embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed)

@tree.command(name="lapor", description="Lapor player yang melanggar")
@app_commands.describe(target="Siapa yang dilapor?", alasan="Alasan laporan", bukti="Link bukti (opsional)")
async def lapor(interaction: discord.Interaction, target: discord.Member, alasan: str, bukti: str = "Tidak ada"):
    cfg = get_guild_config(interaction.guild_id)
    embed = discord.Embed(title="🚨 LAPORAN BARU", color=0xe74c3c)
    embed.add_field(name="🎯 Dilaporkan", value=target.mention, inline=False)
    embed.add_field(name="👤 Pelapor", value=interaction.user.mention, inline=False)
    embed.add_field(name="📝 Alasan", value=alasan, inline=False)
    embed.add_field(name="📸 Bukti", value=bukti, inline=False)
    embed.set_footer(text="made by Izawa • Aethery MC")
    channel = bot.get_channel(int(cfg["whitelist_channel"])) if cfg.get("whitelist_channel") else None
    if channel:
        await channel.send(content=f"<@&{cfg.get('staff_role','')}> Ada laporan baru!" if cfg.get("staff_role") else "", embed=embed)
    await interaction.response.send_message("✅ Laporan udah terkirim ke Staff!", ephemeral=True)

@tree.command(name="saldo", description="Cek uang RP kamu")
async def saldo(interaction: discord.Interaction):
    uang = get_saldo(interaction.guild_id, interaction.user.id)
    embed = discord.Embed(title=f"💰 Saldo - {interaction.user.display_name}", description=f"**Rp {uang:,}**\n\nUang ini buat RP di Kota Aethery!", color=0xf1c40f)
    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed, ephemeral=True)

@tree.command(name="daily", description="Ambil uang harian RP (+500)")
async def daily(interaction: discord.Interaction):
    uang_lama = get_saldo(interaction.guild_id, interaction.user.id)
    uang_baru = set_saldo(interaction.guild_id, interaction.user.id, uang_lama + 500)
    await interaction.response.send_message(f"🎁 +Rp 500! Saldo sekarang: **Rp {uang_baru:,}**", ephemeral=True)

@tree.command(name="addsaldo", description="Nambah saldo RP member (Staff Only)")
@app_commands.describe(member="Siapa yang mau ditambah saldonya?", jumlah="Mau nambah berapa? Contoh: 5000")
async def addsaldo(interaction: discord.Interaction, member: discord.Member, jumlah: int):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff! Command ini khusus Staff / Owner.", ephemeral=True)
        return
    if jumlah <= 0:
        await interaction.response.send_message("❌ Jumlahnya harus lebih dari 0!", ephemeral=True)
        return
    saldo_lama = get_saldo(interaction.guild_id, member.id)
    saldo_baru = set_saldo(interaction.guild_id, member.id, saldo_lama + jumlah)
    embed = discord.Embed(title="💰 SALDO DITAMBAH!", color=0x2ecc71)
    embed.add_field(name="👤 Member", value=member.mention, inline=False)
    embed.add_field(name="➕ Ditambah", value=f"Rp {jumlah:,}", inline=True)
    embed.add_field(name="💰 Saldo Lama", value=f"Rp {saldo_lama:,}", inline=True)
    embed.add_field(name="💰 Saldo Baru", value=f"Rp {saldo_baru:,}", inline=True)
    embed.add_field(name="👮 Oleh", value=interaction.user.mention, inline=False)
    embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed)
    try:
        await member.send(f"🎉 Kamu dapet **+Rp {jumlah:,}** dari Staff di {interaction.guild.name}! Saldo kamu sekarang: **Rp {saldo_baru:,}**")
    except:
        pass

@tree.command(name="kurangsaldo", description="Ngurangin saldo RP member (Staff Only)")
@app_commands.describe(member="Siapa yang mau dikurangin?", jumlah="Mau ngurangin berapa?")
async def kurangsaldo(interaction: discord.Interaction, member: discord.Member, jumlah: int):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    if jumlah <= 0:
        await interaction.response.send_message("❌ Jumlahnya harus lebih dari 0!", ephemeral=True)
        return
    saldo_lama = get_saldo(interaction.guild_id, member.id)
    saldo_baru = set_saldo(interaction.guild_id, member.id, saldo_lama - jumlah)
    await interaction.response.send_message(f"📉 Saldo {member.mention} dikurangin Rp {jumlah:,}. Saldo sekarang: **Rp {saldo_baru:,}** (dari Rp {saldo_lama:,})")

@tree.command(name="setsaldo", description="Setting saldo member jadi angka tertentu (Staff Only)")
@app_commands.describe(member="Siapa yang mau di-setting?", jumlah="Jadi berapa? Contoh: 1000000")
async def setsaldo(interaction: discord.Interaction, member: discord.Member, jumlah: int):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    if jumlah < 0:
        await interaction.response.send_message("❌ Saldo gak boleh minus!", ephemeral=True)
        return
    saldo_lama = get_saldo(interaction.guild_id, member.id)
    saldo_baru = set_saldo(interaction.guild_id, member.id, jumlah)
    embed = discord.Embed(title="⚙️ SALDO DI-SET!", color=0xa855f7)
    embed.add_field(name="👤 Member", value=member.mention, inline=False)
    embed.add_field(name="💰 Dari", value=f"Rp {saldo_lama:,}", inline=True)
    embed.add_field(name="💰 Jadi", value=f"Rp {saldo_baru:,}", inline=True)
    embed.add_field(name="👮 Oleh", value=interaction.user.mention, inline=False)
    embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed)

@tree.command(name="transfer", description="Transfer uang RP ke member lain")
@app_commands.describe(member="Mau transfer ke siapa?", jumlah="Mau transfer berapa?")
async def transfer(interaction: discord.Interaction, member: discord.Member, jumlah: int):
    if member.id == interaction.user.id:
        await interaction.response.send_message("❌ Gak bisa transfer ke diri sendiri!", ephemeral=True)
        return
    if member.bot:
        await interaction.response.send_message("❌ Gak bisa transfer ke bot!", ephemeral=True)
        return
    if jumlah <= 0:
        await interaction.response.send_message("❌ Jumlahnya harus lebih dari 0!", ephemeral=True)
        return
    saldo_saya = get_saldo(interaction.guild_id, interaction.user.id)
    if saldo_saya < jumlah:
        await interaction.response.send_message(f"❌ Saldo kamu kurang! Saldo kamu: **Rp {saldo_saya:,}**, mau transfer: **Rp {jumlah:,}**", ephemeral=True)
        return
    saldo_tujuan = get_saldo(interaction.guild_id, member.id)
    set_saldo(interaction.guild_id, interaction.user.id, saldo_saya - jumlah)
    set_saldo(interaction.guild_id, member.id, saldo_tujuan + jumlah)
    embed = discord.Embed(title="💸 TRANSFER BERHASIL!", color=0x2ecc71)
    embed.add_field(name="👤 Dari", value=interaction.user.mention, inline=True)
    embed.add_field(name="👤 Ke", value=member.mention, inline=True)
    embed.add_field(name="💰 Jumlah", value=f"Rp {jumlah:,}", inline=False)
    embed.add_field(name="💰 Sisa Saldo Kamu", value=f"Rp {saldo_saya - jumlah:,}", inline=False)
    embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed)
    try:
        await member.send(f"💸 Kamu dapet transfer **Rp {jumlah:,}** dari {interaction.user.display_name} di {interaction.guild.name}! Saldo kamu sekarang: **Rp {saldo_tujuan + jumlah:,}**")
    except:
        pass

@tree.command(name="leaderboard", description="Top 10 orang terkaya di server ini")
async def leaderboard(interaction: discord.Interaction):
    data = load_saldo()
    prefix = f"{interaction.guild_id}_"
    list_saldo = []
    for key, val in data.items():
        if key.startswith(prefix):
            try:
                user_id = int(key.split("_")[1])
                list_saldo.append((user_id, val))
            except:
                pass
    if not list_saldo:
        get_saldo(interaction.guild_id, interaction.user.id)
        list_saldo = [(interaction.user.id, 1000)]
    list_saldo.sort(key=lambda x: x[1], reverse=True)
    top10 = list_saldo[:10]
    embed = discord.Embed(title=f"🏆 LEADERBOARD TERKAYA - {interaction.guild.name}", color=0xf1c40f)
    medals = ["🥇", "🥈", "🥉", "4.", "5.", "6.", "7.", "8.", "9.", "10."]
    lines = []
    for i, (uid, uang) in enumerate(top10):
        member = interaction.guild.get_member(uid)
        nama = member.display_name if member else f"<@{uid}>"
        mark = " 👈 KAMU" if uid == interaction.user.id else ""
        lines.append(f"{medals[i]} **{nama}** - Rp {uang:,}{mark}")
    embed.description = "\n".join(lines)
    rank_kamu = next((i+1 for i, (uid, _) in enumerate(list_saldo) if uid == interaction.user.id), None)
    if rank_kamu:
        embed.set_footer(text=f"Rank kamu: #{rank_kamu} • made by Izawa • Aethery MC")
    else:
        embed.set_footer(text="made by Izawa • Aethery MC")
    await interaction.response.send_message(embed=embed)

@tree.command(name="acc", description="Terima whitelist member (Staff Only)")
@app_commands.describe(member="Member yang mau di-ACC")
async def acc_slash(interaction: discord.Interaction, member: discord.Member):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    cfg = get_guild_config(interaction.guild_id)
    try:
        member_role = interaction.guild.get_role(int(cfg["member_role"])) if cfg.get("member_role") else None
        if member_role:
            await member.add_roles(member_role)
        await interaction.response.send_message(f"✅ {member.mention} **DITERIMA!** Selamat datang di {interaction.guild.name}!")
        try:
            await member.send(f"🎉 Whitelist kamu di {interaction.guild.name} DITERIMA!")
        except:
            pass
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal! {e} (Naikin role bot ke paling atas!)", ephemeral=True)

@tree.command(name="tolak", description="Tolak whitelist member (Staff Only)")
@app_commands.describe(member="Member yang mau ditolak", alasan="Alasan ditolak")
async def tolak_slash(interaction: discord.Interaction, member: discord.Member, alasan: str = "Tidak memenuhi syarat"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    await interaction.response.send_message(f"❌ {member.mention} **DITOLAK.** Alasan: {alasan}")
    try:
        await member.send(f"Maaf, whitelist kamu di {interaction.guild.name} ditolak. Alasan: {alasan}")
    except:
        pass

@tree.command(name="mute", description="Mute member (Staff Only)")
@app_commands.describe(member="Member yang di-mute", menit="Berapa menit?", alasan="Alasan")
async def mute(interaction: discord.Interaction, member: discord.Member, menit: int = 10, alasan: str = "Melanggar rules"):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    try:
        await member.timeout(datetime.timedelta(minutes=menit), reason=alasan)
        await interaction.response.send_message(f"🔇 {member.mention} di-mute {menit} menit. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal mute! {e}", ephemeral=True)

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
        await interaction.response.send_message(f"🔨 {member.mention} di-BAN. Alasan: {alasan}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Gagal ban! {e}", ephemeral=True)

@tree.command(name="clear", description="Hapus chat (Staff Only)")
@app_commands.describe(jumlah="Berapa pesan?")
async def clear(interaction: discord.Interaction, jumlah: int = 10):
    if not is_staff(interaction):
        await interaction.response.send_message("❌ Kamu bukan Staff!", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    deleted = await interaction.channel.purge(limit=jumlah)
    await interaction.followup.send(f"🧹 Berhasil hapus {len(deleted)} pesan!", ephemeral=True)

@tree.error
async def on_tree_error(interaction: discord.Interaction, error):
    print(f"ERROR SLASH: {error}")
    if not interaction.response.is_done():
        try:
            await interaction.response.send_message(f"❌ Error: {error}", ephemeral=True)
        except:
            pass

if not os.path.exists(CONFIG_FILE):
    save_config({})
if not os.path.exists(SALDO_FILE):
    save_saldo({})

bot.run(TOKEN)
