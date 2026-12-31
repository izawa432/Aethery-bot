import os, json
from aiohttp import web

HTML = r'''<!DOCTYPE html>
<html lang="id"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Midnight Dream</title>
<style>
*{box-sizing:border-box}body{background:radial-gradient(1000px 500px at 50% -100px,#3b1d6e,#0b0b14);color:#fff;font-family:sans-serif;padding:16px;margin:0;min-height:100vh}
.wrap{max-width:760px;margin:auto}
h1{color:#c084fc;margin:8px 0 2px;text-align:center;letter-spacing:2px}
.sub{color:#aaa;font-size:13px;margin-bottom:14px;text-align:center}
select,input{width:100%;padding:12px;border-radius:12px;border:1px solid #333;background:#14142a;color:#fff;margin-bottom:12px}
.grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-bottom:14px}
.stat{background:rgba(26,26,46,.85);border:1px solid #2d2d44;border-radius:16px;padding:14px;text-align:center}
.stat b{font-size:22px;display:block}.stat span{font-size:11px;color:#aaa}
.card{background:rgba(26,26,46,.85);border:1px solid #2d2d44;border-radius:16px;padding:16px;margin-bottom:14px}
.card h3{margin:0 0 12px}
.item{display:flex;gap:10px;align-items:center;background:#0f0f1a;border:1px solid #2d2d44;border-radius:14px;padding:10px;margin-bottom:8px;cursor:pointer}
.item img{width:42px;height:42px;border-radius:50%}
.item small{color:#aaa}
.dot{width:11px;height:11px;border-radius:50%;margin-left:auto;flex-shrink:0}
.online{background:#22c55e}.idle{background:#facc15}.dnd{background:#ef4444}.offline{background:#6b7280}
.rank{font-size:18px;width:34px;text-align:center;flex-shrink:0}
.bar{background:#222;border-radius:99px;height:8px;margin-top:5px;overflow:hidden}
.bar i{display:block;height:100%;background:linear-gradient(90deg,#7c3aed,#c084fc)}
#modal{display:none;position:fixed;inset:0;background:rgba(0,0,0,.75);padding:20px;z-index:9}
.box{background:#16162a;border:1px solid #3b2d5e;border-radius:20px;max-width:420px;margin:40px auto;padding:22px;text-align:center}
.box img{width:96px;height:96px;border-radius:50%;border:3px solid #7c3aed}
.chip{display:inline-block;background:#26264a;border-radius:99px;padding:4px 10px;margin:3px;font-size:12px}
button{background:#7c3aed;color:#fff;border:0;border-radius:12px;padding:11px 22px;margin-top:14px;width:100%}
</style></head><body><div class="wrap">
<h1>🌙 MIDNIGHT DREAM</h1>
<div class="sub" id="info">Memuat data dari bot...</div>
<select id="server" onchange="muat()"></select>
<div class="grid">
<div class="stat"><b id="total">0</b><span>👥 Total Member</span></div>
<div class="stat"><b id="on" style="color:#4ade80">0</b><span>🟢 Online</span></div>
<div class="stat"><b id="off" style="color:#888">0</b><span>⚫ Offline</span></div>
<div class="stat"><b id="bots">0</b><span>🤖 Bot</span></div>
<div class="stat"><b id="ch">0</b><span>💬 Channel</span></div>
<div class="stat"><b id="roles">0</b><span>🎭 Role</span></div>
</div>
<div class="card"><h3>🏆 Leaderboard Level</h3><div id="board"></div></div>
<div class="card"><h3>👥 Member</h3>
<input id="cari" placeholder="🔍 Cari nama..." oninput="tampil()">
<div id="list"></div></div>
</div>
<div id="modal" onclick="if(event.target==this)this.style.display='none'"><div class="box" id="profil"></div></div>
<script>
let members=[];
async function muat(){
 const sel=document.getElementById('server');
 const q=sel.value?'?guild='+sel.value:'';
 const r=await fetch('/api/data'+q); const d=await r.json();
 members=d.members;
 if(!sel.options.length){
  sel.innerHTML=d.guilds.map(g=>'<option value="'+g.id+'">'+g.name+' ('+g.count+' member)</option>').join('');
  sel.value=d.guild_id;
 }
 document.getElementById('info').innerText='Server: '+d.guild+' • Bot: '+d.bot;
 for(const [id,v] of [['total',d.total],['on',d.online],['off',d.offline],['bots',d.bots],['ch',d.channels],['roles',d.roles]])
  document.getElementById(id).innerText=v;
 const medal=['🥇','🥈','🥉'];
 document.getElementById('board').innerHTML=d.leaderboard.map((m,i)=>
  '<div class="item" onclick="profil('+members.findIndex(x=>x.id==m.id)+')"><div class="rank">'+(medal[i]||'#'+(i+1))+'</div><img src="'+m.avatar+'"><div style="flex:1"><b>'+m.name+'</b> <small>Level '+m.level+'</small><div class="bar"><i style="width:'+m.persen+'%"></i></div><small>'+m.xp+' / '+m.need+' XP</small></div></div>'
 ).join('')||'<small>Belum ada data level. Chat dulu di server ya.</small>';
 tampil();
}
function tampil(){
 const q=document.getElementById('cari').value.toLowerCase();
 const list=members.filter(m=>m.name.toLowerCase().includes(q));
 document.getElementById('list').innerHTML=list.map(m=>
  '<div class="item" onclick="profil('+members.indexOf(m)+')"><img src="'+m.avatar+'"><div><b>'+m.name+'</b><br><small>'+m.status+' • '+m.role+' • Lv '+m.level+'</small></div><div class="dot '+m.status+'"></div></div>'
 ).join('')||'<small>Tidak ada member.</small>';
}
function profil(i){
 const m=members[i]; if(!m)return;
 document.getElementById('profil').innerHTML=
  '<img src="'+m.avatar+'"><h2 style="margin:10px 0 2px">'+m.name+'</h2><small>@'+m.username+' • '+m.status+'</small>'+
  (m.activity?'<p>🎧 '+m.activity+'</p>':'')+
  '<p>⭐ Level <b>'+m.level+'</b> • '+m.xp+' XP'+(m.rank?' • Peringkat #'+m.rank:'')+'</p>'+
  '<div class="bar"><i style="width:'+m.persen+'%"></i></div><small>'+m.xp+' / '+m.need+' XP ke level berikutnya</small>'+
  '<p><small>Gabung server: '+m.joined+'<br>Akun dibuat: '+m.created+'</small></p>'+
  '<div>'+m.roles.map(r=>'<span class="chip">'+r+'</span>').join('')+'</div>'+
  '<button onclick="document.getElementById(\'modal\').style.display=\'none\'">Tutup</button>';
 document.getElementById('modal').style.display='block';
}
muat(); setInterval(muat,30000);
</script></body></html>'''

def load_levels(gid):
    try:
        with open(os.path.join(os.getenv("DATA_DIR", "."), "levels.json")) as f:
            return json.load(f).get(str(gid), {})
    except Exception:
        return {}

def buat_app(bot):
    async def index(request):
        return web.Response(text=HTML, content_type="text/html")

    async def api_data(request):
        guilds = sorted(bot.guilds, key=lambda g: g.member_count or 0, reverse=True)
        if not guilds:
            return web.json_response({"guild": "-", "guild_id": "", "guilds": [], "bot": str(bot.user), "total": 0, "online": 0, "offline": 0, "bots": 0, "channels": 0, "roles": 0, "members": [], "leaderboard": []})
        gid = request.query.get("guild", "")
        guild = next((g for g in guilds if str(g.id) == gid), guilds[0])
        levels = load_levels(guild.id)
        urut = sorted(levels.items(), key=lambda kv: (kv[1].get("level", 1), kv[1].get("xp", 0)), reverse=True)
        rank = {uid: i + 1 for i, (uid, _) in enumerate(urut)}
        members = []
        for m in guild.members:
            if m.bot:
                continue
            lv = levels.get(str(m.id), {"xp": 0, "level": 1})
            need = lv.get("level", 1) * 100
            members.append({
                "id": str(m.id),
                "name": m.display_name,
                "username": m.name,
                "avatar": str(m.display_avatar.url),
                "status": str(m.status),
                "role": m.top_role.name if m.top_role else "Member",
                "roles": [r.name for r in reversed(m.roles) if r.name != "@everyone"],
                "joined": m.joined_at.strftime("%d %b %Y") if m.joined_at else "-",
                "created": m.created_at.strftime("%d %b %Y"),
                "activity": m.activity.name if m.activity and m.activity.name else "",
                "level": lv.get("level", 1),
                "xp": lv.get("xp", 0),
                "need": need,
                "persen": min(100, int(lv.get("xp", 0) / need * 100)) if need else 0,
                "rank": rank.get(str(m.id), 0),
            })
        members.sort(key=lambda x: (x["status"] == "offline", x["name"].lower()))
        online = sum(1 for m in members if m["status"] != "offline")
        by_id = {m["id"]: m for m in members}
        board = [by_id[uid] for uid, _ in urut if uid in by_id][:10]
        return web.json_response({
            "guild": guild.name,
            "guild_id": str(guild.id),
            "guilds": [{"id": str(g.id), "name": g.name, "count": g.member_count or 0} for g in guilds],
            "bot": str(bot.user),
            "total": len(members),
            "online": online,
            "offline": len(members) - online,
            "bots": sum(1 for m in guild.members if m.bot),
            "channels": len(guild.channels),
            "roles": len(guild.roles),
            "members": members,
            "leaderboard": board,
        })

    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/api/data", api_data)
    return app

async def start_web(bot):
    port = int(os.getenv("PORT", "8080"))
    runner = web.AppRunner(buat_app(bot))
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()
    print(f"🌐 Web Midnight jalan di port {port}")
