import os, sqlite3, secrets, hmac, json, re
from flask import Flask, request, session, redirect, render_template_string, abort
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__)
def db():
 c=sqlite3.connect(os.environ.get("DATABASE_PATH","nursery.db")); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.executescript("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT); CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,name TEXT,phone TEXT,address TEXT,items TEXT,subtotal INTEGER,tax INTEGER,token TEXT UNIQUE,status TEXT DEFAULT 'Confirmed',paid INTEGER DEFAULT 0,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY,oid INTEGER,email TEXT,issue TEXT,message TEXT,token TEXT UNIQUE,status TEXT DEFAULT 'Pending',reply TEXT DEFAULT '');")
 c.execute("INSERT OR IGNORE INTO settings VALUES ('secret',?)",(secrets.token_hex(32),))
 c.execute("INSERT OR IGNORE INTO settings VALUES ('gst','0')")
 app.secret_key=c.execute("SELECT v FROM settings WHERE k='secret'").fetchone()[0]
 if os.environ.get("ADMIN_PASSWORD"):
  p=os.environ["ADMIN_PASSWORD"]
  if len(p)<12: raise RuntimeError("Admin password must have 12+ characters")
  c.execute("INSERT OR REPLACE INTO settings VALUES ('password',?)",(generate_password_hash(p),))
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax",SESSION_COOKIE_SECURE=os.environ.get("RENDER")=="true")
PLANTS=[("Money Plant",149,"🌿"),("Snake Plant",299,"🪴"),("Aloe Vera",99,"🌱"),("Peace Lily",349,"🌼"),("Areca Palm",399,"🌴"),("Jade Plant",199,"🍃")]
EMAIL="0832CS1357tushar@cdgi.edu.in"
F='<input type="hidden" name="csrf" value="{{csrf}}">'
def page(body,**kw):
 if "csrf" not in session:session["csrf"]=secrets.token_hex(24)
 return render_template_string("""<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Jay Sawariya Seth Plant Serive</title><style>*{box-sizing:border-box}body{margin:0;background:#f4f7ef;color:#173b2c;font:16px system-ui}header{background:#164e35;color:white;padding:24px}nav a{color:white;margin-right:20px}main{max-width:1050px;margin:30px auto;padding:0 18px}article,section{background:white;padding:22px;border-radius:16px;margin-bottom:16px;border:1px solid #dbe5d9}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px}.plant{font-size:75px;text-align:center;background:#e8f2e1}input,textarea,select,button{font:inherit;padding:12px;border:1px solid #b8cbbd;border-radius:8px;margin:6px 0;max-width:100%}input,textarea,select{width:100%}button{background:#176344;color:white;cursor:pointer}a{color:#176344}table{width:100%;border-collapse:collapse}td,th{padding:10px;text-align:left;border-bottom:1px solid #ddd}@media print{nav,button,footer{display:none}}</style><header><h2>JAY SAWARIYA SETH PLANT SERIVE</h2><nav><a href="/">Shop</a><a href="/support">Support</a><a href="/admin">Admin</a></nav></header><main>"""+body+'<footer><a href="mailto:'+EMAIL+'">Email support</a></footer></main></html>',csrf=session["csrf"],**kw)
@app.before_request
def protect():
 if request.method=="POST" and not hmac.compare_digest(session.get("csrf","!"),request.form.get("csrf","")):abort(403)
def gst():
 with db() as c:return int(c.execute("SELECT v FROM settings WHERE k='gst'").fetchone()[0])
@app.get("/")
def home():
 return page('<h1>Bring nature home</h1><form method="post" action="/order">'+F+'<div class="grid">{% for n,p,e in plants %}<article><div class="plant">{{e}}</div><h2>{{n}}</h2>₹{{p}}<input type="number" name="q{{loop.index0}}" min="0" max="99" value="0"></article>{% endfor %}</div><section><h2>Delivery details</h2><input required name="name" placeholder="Full name"><input required name="phone" pattern="[0-9]{10}" placeholder="Mobile"><textarea required name="address" placeholder="Full address and PIN"></textarea><p>Cash on delivery only · GST {{rate}}%</p><button>Place order</button></section></form>',plants=PLANTS,rate=gst())
@app.post("/order")
def order():
 try:qs=[int(request.form.get("q"+str(i),0)) for i in range(len(PLANTS))]
 except ValueError:abort(400)
 n,p,a=[request.form.get(k,"").strip() for k in ("name","phone","address")]
 if not n or not a or not re.fullmatch(r"[0-9]{10}",p) or not any(qs) or any(q<0 or q>99 for q in qs):abort(400)
 items=[(x[0],q,x[1]*100) for x,q in zip(PLANTS,qs) if q]; sub=sum(q*r for _,q,r in items); tax=(sub*gst()+50)//100; token=secrets.token_urlsafe(24)
 with db() as c:
  c.execute("BEGIN IMMEDIATE")
  oid=c.execute("SELECT COALESCE(MAX(id),999)+1 FROM orders").fetchone()[0]
  if oid>9999:abort(409)
  c.execute("INSERT INTO orders(id,name,phone,address,items,subtotal,tax,token) VALUES(?,?,?,?,?,?,?,?)",(oid,n,p,a,json.dumps(items),sub,tax,token))
 return redirect("/invoice/"+token)
@app.get("/invoice/<token>")
def invoice(token):
 with db() as c:o=c.execute("SELECT * FROM orders WHERE token=?",(token,)).fetchone()
 if not o:abort(404)
 return page('<section><h1>Order invoice #{{o.id}}</h1><p>{{o.created}} UTC · {{o.status}}</p><p>{{o.name}} · {{o.phone}}<br>{{o.address}}</p><table><tr><th>Plant</th><th>Qty</th><th>Rate</th><th>Amount</th></tr>{% for n,q,r in items %}<tr><td>{{n}}</td><td>{{q}}</td><td>₹{{"%.2f"|format(r/100)}}</td><td>₹{{"%.2f"|format(q*r/100)}}</td></tr>{% endfor %}</table><p>Subtotal ₹{{"%.2f"|format(o.subtotal/100)}}</p><p>GST ₹{{"%.2f"|format(o.tax/100)}}</p><h2>Total ₹{{"%.2f"|format((o.subtotal+o.tax)/100)}}</h2><p>COD · {{"Paid" if o.paid else "Unpaid"}}</p><p>Support: '+EMAIL+'</p><button onclick="print()">Print / Save PDF</button><p>Save this private invoice link.</p></section>',o=o,items=json.loads(o["items"]))
@app.route("/support",methods=["GET","POST"])
def support():
 if request.method=="POST":
  token=secrets.token_urlsafe(24)
  with db() as c:
   if not c.execute("SELECT id FROM orders WHERE id=? AND phone=?",(request.form["oid"],request.form["phone"])).fetchone():abort(400)
   c.execute("INSERT INTO tickets(oid,email,issue,message,token) VALUES(?,?,?,?,?)",(request.form["oid"],request.form["email"],request.form["issue"],request.form["message"],token))
  return redirect("/ticket/"+token)
 return page('<section><h1>Raise a ticket</h1><a href="mailto:'+EMAIL+'">Email an agent</a><form method="post">'+F+'<input required name="oid" pattern="[0-9]{4}" placeholder="Order ID"><input required name="phone" placeholder="Order mobile"><input required type="email" name="email" placeholder="Email"><select name="issue"><option>Delivery delay</option><option>Damaged plant</option><option>Wrong plant</option><option>Invoice issue</option><option>Other</option></select><textarea required name="message" placeholder="Describe issue"></textarea><button>Raise ticket</button></form></section>')
@app.get("/ticket/<token>")
def ticket(token):
 with db() as c:t=c.execute("SELECT * FROM tickets WHERE token=?",(token,)).fetchone()
 if not t:abort(404)
 return page('<section><h1>TKT-{{t.id}}</h1><p>Order {{t.oid}} · {{t.status}}</p><p>{{t.issue}}: {{t.message}}</p><h3>Agent reply</h3><p>{{t.reply or "Awaiting response"}}</p><p>Save this private link.</p></section>',t=t)
@app.route("/admin",methods=["GET","POST"])
def admin():
 if request.method=="POST":
  with db() as c:r=c.execute("SELECT v FROM settings WHERE k='password'").fetchone()
  if r and request.form.get("username")=="admin" and check_password_hash(r[0],request.form.get("password","")):session["admin"]=True;return redirect("/admin")
  abort(403)
 if not session.get("admin"):return page('<section><h1>Admin login</h1><form method="post">'+F+'<input required name="username" placeholder="Username"><input required type="password" name="password" placeholder="Password"><button>Login</button></form></section>')
 with db() as c:orders=c.execute("SELECT * FROM orders ORDER BY id DESC").fetchall();tickets=c.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
 return page('<h1>Admin dashboard</h1><form method="post" action="/logout">'+F+'<button>Logout</button></form><form method="post" action="/update">'+F+'<input type="hidden" name="kind" value="gst"><select name="status"><option value="0">0%</option><option value="18" {% if rate==18 %}selected{% endif %}>18%</option></select><button>Save verified GST rate</button></form><h2>Orders ({{orders|length}})</h2>{% for o in orders %}<article>#{{o.id}} · {{o.name}} · {{o.phone}}<p>{{o.address}}</p><a href="/invoice/{{o.token}}">Invoice</a><form method="post" action="/update">'+F+'<input type="hidden" name="kind" value="order"><input type="hidden" name="id" value="{{o.id}}"><select name="status">{% for s in ["Confirmed","Shipped","Delivered","Cancelled"] %}<option {% if s==o.status %}selected{% endif %}>{{s}}</option>{% endfor %}</select><label><input style="width:auto" type="checkbox" name="paid" {% if o.paid %}checked{% endif %}>COD received</label><button>Update</button></form></article>{% endfor %}<h2>Tickets ({{tickets|length}})</h2>{% for t in tickets %}<article>TKT-{{t.id}} · {{t.email}} · {{t.issue}}<p>{{t.message}}</p><form method="post" action="/update">'+F+'<input type="hidden" name="kind" value="ticket"><input type="hidden" name="id" value="{{t.id}}"><select name="status">{% for s in ["Pending","In Progress","Resolved","Closed"] %}<option {% if s==t.status %}selected{% endif %}>{{s}}</option>{% endfor %}</select><textarea name="reply">{{t.reply}}</textarea><button>Save reply</button></form></article>{% endfor %}',orders=orders,tickets=tickets,rate=gst())
@app.post("/update")
def update():
 if not session.get("admin"):abort(403)
 k,s,i=request.form["kind"],request.form["status"],request.form.get("id")
 with db() as c:
  if k=="gst" and s in ("0","18"):c.execute("UPDATE settings SET v=? WHERE k='gst'",(s,))
  elif k=="order" and s in ("Confirmed","Shipped","Delivered","Cancelled"):c.execute("UPDATE orders SET status=?,paid=? WHERE id=?",(s,int("paid" in request.form),i))
  elif k=="ticket" and s in ("Pending","In Progress","Resolved","Closed"):c.execute("UPDATE tickets SET status=?,reply=? WHERE id=?",(s,request.form.get("reply",""),i))
  else:abort(400)
 return redirect("/admin")
@app.post("/logout")
def logout():
 session.clear();return redirect("/")
if __name__=="__main__":
 app.run(host="0.0.0.0",port=int(os.environ.get("PORT","5000")))
