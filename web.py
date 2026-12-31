import os
from aiohttp import web

HTML = """<!DOCTYPE html>
<html lang="id"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Midnight Dream</title>
<style>
body{background:#0b0b14;color:#fff;font-family:sans-serif;padding:16px;margin:0}
h1{color:#c084fc;margin:0}.sub{color:#aaa;font-size:13px;margin-bottom:12px}
select,input{width:100%;box-sizing:border-box;padding:11px;border-radius:12px;border:1px solid #333;background:#0a0a12;color:#fff;margin-bottom:12px}
.grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-bottom:16px}
.stat{background:#1a1a2e;border:1px solid #2d2d44;border-radius:16px;padding:14px;text-align:center}
.stat b{font-size:22px;display:block}.stat span{font-size:11px;color:#aaa}
.card{background:#1a1a2e;border:1px solid #2d2d44;border-radius:16px;padding:16px}
.item{display:flex;gap:10px;align-items:center;background:#0f0f1a;border:1px solid #2d2d44;border-radius:14px;padding:10px;margin-bottom:8px}
.item img{width:42px;height:42px;border-radius:50%}
.item small{color:#aaa}
.dot{width:11px;height:11px;border-radius:50%;margin-left:auto;flex-shrink:0}
.online{background:#22c55e}.idle{background:#facc15}.dnd{background:#ef4444}.offline{background:#6b7280}
</style></head><body>
<h1>🌙 MIDNIGHT DREAM</h1>
<div class="sub" id="info">Memuat data dari bot...</div>
<select id="server" onchange="muat()"></select>
<div class="grid">
<div class="stat"><b id="total">0</b><span>Total Member</span></div>
<div class="stat"><b id="on" style="color:#4ade80">0</b><span>🟢 Online</span></div>
<div class="stat"><b id="off" style="color:#888">0</b><span>⚫ Offline</span></div>
</div>
<div class="card"><h3>👥 Member</h3>
<input id="cari" placeholder="🔍 Cari nama..." oninput="tampil()">
<div id="list"></div></div>
<script>
let members=[];
async function muat(){
  const sel=document.getElementById('server');
  const q=sel.value ? '?guild='+sel.value : '';
  const r=await fetch('/api/data'+q); const d=await r.json();
  members=d.members;
  if(!sel.options.length){
    sel.innerHTML=d.guilds.map(g=>'<option value="'+g.id+'">'+g.name+' ('+g.count+' member)</option>').join('');
    sel.value=d.guild_id;
  }
  document.getElementById('info').innerText='Server: '+d.guild+' • Bot: '+d.bot;
  document.getElementById('total').innerText=d.total;
  document.getElementById('on').innerText=d.online;
  document.getElementById('off').innerText=d.offline;
  tampil();
}
function tampil(){
  const q=document.getElementById('cari').value.toLowerCase();
  const list=members.filter(m=>m.name.toLowerCase().includes(q));
  document.getElementById('list').innerHTML=list.map(m=>
   '<div class="item"><img src="'+m.avatar+'"><div><b>'+m.name+'</b><br><small>'+m.status+' • '+m.role+'</small></div><div class="dot '+m.status+'"></div></div>'
  ).join('')||'<small>Tidak ada member.</small>';
}
muat(); setInterval(muat,30000);
</script></body></html>"""

def buat_app(bot):
    async def index(request):
        return web.Response(text=HTML, content_type="text/html")

    async def api_data(request):
        guilds = sorted(bot.guilds, key=lambda g: g.member_count or 0, reverse=True)
        if not guilds:
            return web.json_response({"guild": "-", "guild_id": "", "guilds": [], "bot": str(bot.user), "total": 0, "online": 0, "offline": 0, "members": []})
        gid = request.query.get("guild", "")
        guild = next((g for g in guilds if str(g.id) == gid), guilds[0])
        members = []
        for m in guild.members:
            if m.bot:
                continue
            members.append({
                "name": m.display_name,
                "avatar": str(m.display_avatar.url),
                "status": str(m.status),
                "role": m.top_role.name if m.top_role else "Member",
            })
        members.sort(key=lambda x: (x["status"] == "offline", x["name"].lower()))
        online = sum(1 for m in members if m["status"] != "offline")
        return web.json_response({
            "guild": guild.name,
            "guild_id": str(guild.id),
            "guilds": [{"id": str(g.id), "name": g.name, "count": g.member_count or 0} for g in guilds],
            "bot": str(bot.user),
            "total": len(members),
            "online": online,
            "offline": len(members) - online,
            "members": members,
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
