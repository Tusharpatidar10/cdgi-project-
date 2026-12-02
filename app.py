import os, sqlite3, secrets, hmac, json, re
from urllib.request import urlopen
import smtplib, ssl
from email.message import EmailMessage
from flask import jsonify
from flask import Flask, request, session, redirect, render_template_string, abort, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__)
import psycopg
from psycopg.rows import dict_row
class Row(dict):
 def __getitem__(self,k):
  return list(self.values())[k] if isinstance(k,int) else super().__getitem__(k)
def row_factory(cursor):
 names=[col.name for col in cursor.description] if cursor.description else []
 return lambda values: Row(zip(names,values))
class DB:
 def __enter__(self):
  self.conn=psycopg.connect(os.environ["DATABASE_URL"],sslmode="require",options="-c search_path=nursery",row_factory=row_factory)
  return self
 def __exit__(self,*args):
  try:
   if args[0]: self.conn.rollback()
   else: self.conn.commit()
  finally: self.conn.close()
 def execute(self,sql,params=()):
  if sql=="BEGIN IMMEDIATE": sql="LOCK TABLE orders IN EXCLUSIVE MODE"
  return self.conn.execute(sql.replace("?","%s"),params)
 def executemany(self,sql,params):
  with self.conn.cursor() as cur: cur.executemany(sql.replace("?","%s"),params)
def db(): return DB()
with db() as c:
 c.execute("INSERT INTO settings VALUES ('secret',?) ON CONFLICT DO NOTHING",(secrets.token_hex(32),))
 c.execute("INSERT INTO settings VALUES ('gst','0') ON CONFLICT DO NOTHING")
 app.secret_key=c.execute("SELECT v FROM settings WHERE k='secret'").fetchone()[0]
 if os.environ.get("ADMIN_PASSWORD"):
  p=os.environ["ADMIN_PASSWORD"]
  if len(p)<12: raise RuntimeError("Admin password must have 12+ characters")
  c.execute("INSERT INTO settings VALUES ('password',?) ON CONFLICT (k) DO UPDATE SET v=EXCLUDED.v",(generate_password_hash(p),))
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax",SESSION_COOKIE_SECURE=os.environ.get("RENDER")=="true")
PLANTS=[("Money Plant",149,"🌿"),("Snake Plant",299,"🪴"),("Aloe Vera",99,"🌱"),("Peace Lily",349,"🌼"),("Areca Palm",399,"🌴"),("Jade Plant",199,"🍃"),("Tulsi",79,"🌿"),("Rose",149,"🌹"),("Hibiscus",179,"🌺"),("Marigold",69,"🌼"),("Jasmine",199,"🌸"),("Bougainvillea",249,"🌺"),("Rubber Plant",399,"🪴"),("Spider Plant",179,"🌱"),("ZZ Plant",449,"🪴"),("Monstera",599,"🌿"),("Cactus",129,"🌵"),("Lucky Bamboo",249,"🎋"),("Croton",229,"🍃"),("Chrysanthemum",149,"🌼"),("Curry Leaf",129,"🌿"),("Lemon Plant",249,"🍋"),("Guava Plant",299,"🌳"),("Mango Sapling",349,"🌳")]
with db() as c:
 if not c.execute("SELECT 1 FROM settings WHERE k='catalogue_seeded'").fetchone():
  c.executemany("INSERT INTO catalogue(name,price,emoji) VALUES(?,?,?)",PLANTS)
  c.execute("INSERT INTO settings VALUES('catalogue_seeded','1')")
PHOTO_SPECIES=dict(zip([p[0] for p in PLANTS],["Epipremnum aureum","Dracaena trifasciata","Aloe vera","Spathiphyllum wallisii","Dypsis lutescens","Crassula ovata","Ocimum tenuiflorum","Rosa","Hibiscus rosa-sinensis","Tagetes erecta","Jasminum sambac","Bougainvillea glabra","Ficus elastica","Chlorophytum comosum","Zamioculcas zamiifolia","Monstera deliciosa","Mammillaria","Dracaena sanderiana","Codiaeum variegatum","Chrysanthemum morifolium","Murraya koenigii","Citrus limon","Psidium guajava","Mangifera indica"]))
@app.get("/plant-photo/<int:pid>")
def plant_photo(pid):
 with db() as c:p=c.execute("SELECT name,photo FROM catalogue WHERE id=?",(pid,)).fetchone()
 if not p:abort(404)
 if p["photo"]:return redirect(p["photo"])
 species=PHOTO_SPECIES.get(p["name"])
 if not species:abort(404)
 from urllib.parse import urlencode
 from urllib.request import Request
 try:
  url="https://en.wikipedia.org/w/api.php?"+urlencode({"action":"query","titles":species,"prop":"pageimages","pithumbsize":500,"format":"json","redirects":1})
  with urlopen(Request(url,headers={"User-Agent":"NurseryCatalogue/1.0 (plant reference images; contact: 0832CS1357tushar@cdgi.edu.in)"}),timeout=8) as response:data=json.load(response)
  item=next(iter(data["query"]["pages"].values()))
  return redirect(item["thumbnail"]["source"],code=302)
 except Exception:abort(404)
def catalogue():
 with db() as c:return c.execute("SELECT * FROM catalogue ORDER BY id").fetchall()
EMAIL="0832CS1357tushar@cdgi.edu.in"
F='<input type="hidden" name="csrf" value="{{csrf}}">'
def page(body,**kw):
 if "csrf" not in session:session["csrf"]=secrets.token_hex(24)
 return render_template_string("""<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Jay Sawariya Seth Plant Serive</title><style>*{box-sizing:border-box}body{margin:0;background:#f4f7ef;color:#173b2c;font:16px system-ui}header{background:#164e35;color:white;padding:24px}nav a{color:white;margin-right:20px}main{max-width:1050px;margin:30px auto;padding:0 18px}article,section{background:white;padding:22px;border-radius:16px;margin-bottom:16px;border:1px solid #dbe5d9}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px}.plant{font-size:75px;text-align:center;background:#e8f2e1}input,textarea,select,button{font:inherit;padding:12px;border:1px solid #b8cbbd;border-radius:8px;margin:6px 0;max-width:100%}input,textarea,select{width:100%}button{background:#176344;color:white;cursor:pointer}a{color:#176344}table{width:100%;border-collapse:collapse}td,th{padding:10px;text-align:left;border-bottom:1px solid #ddd}@media print{nav,button,footer{display:none}}body{background:linear-gradient(135deg,#e0f7e8,#fff5d8)}header{background:linear-gradient(110deg,#07553d,#279b63);position:relative}header h2{font-size:clamp(18px,4vw,28px)}article,section{box-shadow:0 8px 25px #174b2920}.plant{border-radius:12px;background:linear-gradient(135deg,#d1f4d4,#fff0bb)}button{background:linear-gradient(100deg,#087b49,#32a66a);font-weight:700}.hero{background:linear-gradient(110deg,#126443,#50a76b);color:white;padding:35px;border-radius:22px;margin-bottom:20px}.fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}.cart{position:sticky;bottom:0;background:#fff;padding:14px;border-radius:14px;box-shadow:0 -3px 20px #173b2c22;z-index:2}.error{background:#fff0e9;color:#9a3412;padding:15px;border-radius:12px}@media(max-width:600px){main{padding:0 10px;margin:15px auto}.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}article{padding:10px}article h2{font-size:16px}.plant{font-size:48px}section{padding:15px}input,select,textarea,button{font-size:16px}table{font-size:12px}td,th{padding:5px}.hero{padding:22px}}.stepper{display:flex;align-items:center;gap:5px;background:#eaf6ed;border-radius:14px;padding:5px}.stepper button{min-width:36px;padding:8px;margin:0}.stepper input{min-width:0;text-align:center;margin:0;border:0;background:white;appearance:textfield}.stepper input::-webkit-inner-spin-button{appearance:none}.cartdetails{max-height:180px;overflow:auto}.cartline{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid #eee}.cart button{margin-left:8px}.cart summary{cursor:pointer;font-weight:700}.storetools{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:18px 0}.storetools input{flex:1;min-width:180px;background:white;border:2px solid #b6e1c7}.storetools select{width:auto}.product{position:relative;transition:transform .18s,box-shadow .18s;overflow:hidden;background:white;border:1px solid #d9e8df}.product:hover{transform:translateY(-3px);box-shadow:0 12px 28px #17634430}.product .plant{padding:20px 0;min-height:130px;background:linear-gradient(135deg,#c5f2da,#fff2b9)}.product:nth-child(3n) .plant{background:linear-gradient(135deg,#d8e6ff,#e7f9ce)}.product:nth-child(3n+1) .plant{background:linear-gradient(135deg,#ffe4ce,#d5f5d9)}.product h2{margin:12px 0 5px}.product strong{font-size:23px;color:#12563c}.product small{display:block;color:#526b60;margin:6px 0}.addcart{width:100%;background:linear-gradient(100deg,#ffbd35,#ff8d32);color:#382300;border:0}.stepper{margin-top:8px}.hero{background:linear-gradient(110deg,#075b43,#178f70 55%,#428eaa);position:relative}.hero h1{font-size:clamp(26px,5vw,44px);margin:8px 0}.hero a{display:inline-block;background:#ffce54;color:#253b25;padding:12px 20px;border-radius:9px;font-weight:700;text-decoration:none}.benefits{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}.benefits span{background:white;border:1px solid #d4e7d8;padding:10px 14px;border-radius:12px;font-size:14px}.cart{border:2px solid #98d5b0}.cartline{align-items:center;gap:8px}.cartline button{font-size:12px;padding:6px}.cart summary{color:#075b43}nav{display:flex;flex-wrap:wrap;gap:10px}nav a{margin:0;padding:6px 10px;background:#ffffff18;border-radius:8px;text-decoration:none}@media(max-width:600px){.product .plant{min-height:90px;padding:12px 0}.product strong{font-size:19px}.addcart{font-size:14px;padding:10px 4px}.stepper button{min-width:28px;padding:6px}.benefits span{font-size:12px}.cartline{font-size:13px}}nav a{background:#ffffff24;border:1px solid #ffffff45;padding:11px 16px;font-weight:700;box-shadow:0 3px 8px #0001}nav a:hover{background:#ffcf58;color:#173b2c}.checkoutbtn{background:linear-gradient(110deg,#ffb52b,#ff812c);color:#392300;border:0;padding:15px 25px;font-size:17px;border-radius:12px}.checkoutbox{border:2px solid #8bcda6}footer{background:#103e30;color:white;padding:28px;border-radius:18px;margin-top:28px}footer a{color:#c7f6d8}footer .footgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:20px}.offer{display:inline-block;background:#dff6e3;color:#14532d;padding:5px 9px;border-radius:8px;font-weight:bold}.oldprice{color:#777;text-decoration:line-through;margin-right:8px}.topcart{position:absolute;right:24px;top:18px;background:#ffce54;color:#173b2c;border:0;border-radius:14px;padding:12px 18px;text-decoration:none;font-weight:800}.topcart span{background:#173b2c;color:white;border-radius:20px;padding:3px 8px}.plant img{width:100%;height:180px;object-fit:cover;border-radius:12px}.product .plant{padding:0;overflow:hidden}.cart{position:fixed;top:85px;right:18px;bottom:auto;width:min(420px,94vw);z-index:20;max-height:75vh;overflow:auto;box-shadow:0 12px 45px #0004}.cart[hidden]{display:none}.cartclose{float:right;padding:5px 10px}@media(max-width:600px){header h2{padding-right:85px}.topcart{right:10px;top:12px;padding:8px}.plant img{height:125px}}.promos{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:20px 0}.promo{padding:24px;border-radius:20px;color:white;box-shadow:0 8px 24px #173b2c25;background:linear-gradient(120deg,#7b1648,#d83d68,#f28a38)}.promo:nth-child(2){background:linear-gradient(120deg,#075b43,#15956d,#087c91)}.promo h2{font-size:clamp(28px,5vw,42px);margin:8px 0}.promo button{background:#ffda69;color:#263624;border:0}.promo p{margin:8px 0}</style><header><h2>JAY SAWARIYA SETH PLANT SERIVE</h2><a class="topcart" href="/#cart" onclick="if(typeof toggleCart===&quot;function&quot;){toggleCart();return false}">🛒 Cart <span id="topcount">0</span></a><nav><a href="/">Shop</a><a href="/track">Track Order</a><a href="/account">Customer Login / My Account</a><a href="/support">Support</a><a href="/admin">Admin</a></nav></header><main>"""+body+'<footer><div class="footgrid"><div><h3>JAY SAWARIYA SETH PLANT SERIVE</h3><p>Plants and garden essentials · Cash on delivery</p></div><div><h3>Quick links</h3><p><a href="/">Shop</a> · <a href="/account">My Account</a></p><p><a href="/track">Track Order</a></p></div><div><h3>Customer support</h3><p><a href="mailto:'+EMAIL+'">'+EMAIL+'</a></p><p><a href="/support">Raise a support ticket</a></p></div></div><hr><p>© 2026 JAY SAWARIYA SETH PLANT SERIVE. All rights reserved.</p></footer></main></html>',csrf=session["csrf"],**kw)
@app.before_request
def protect():
 if request.method=="POST" and not hmac.compare_digest(session.get("csrf","!"),request.form.get("csrf","")):abort(403)
def gst():
 with db() as c:return int(c.execute("SELECT v FROM settings WHERE k='gst'").fetchone()[0])
@app.get("/pin/<pin>")
def pin_lookup(pin):
 if not re.fullmatch(r"[1-9][0-9]{5}",pin):return jsonify(error="Invalid PIN"),400
 try:
  with urlopen("https://api.postalpincode.in/pincode/"+pin,timeout=5) as response:data=json.load(response)
  offices=data[0].get("PostOffice") or []
  if offices:return jsonify(state=offices[0]["State"],district=offices[0]["District"],city=offices[0]["District"],offices=[o["Name"] for o in offices])
 except Exception:pass
 return jsonify(error="PIN lookup unavailable. Enter city and state manually."),404
@app.get("/founder-photo")
def founder_photo():
 for name in sorted(os.listdir(app.root_path)):
  if name.startswith("WhatsApp Image 2026-12-01 at 11.45.06 AM") and name.lower().endswith((".jpg",".jpeg",".webp",".png")):
   return send_from_directory(app.root_path,name)
 return abort(404)
@app.get("/")
def home():
 return shop()
def shop(error="",values=None):
 if values is None and session.get("customer_id"):
  with db() as c:customer=c.execute("SELECT phone FROM customers WHERE id=?",(session["customer_id"],)).fetchone()
  if customer:values={"phone":customer["phone"]}
 return page("""<section style="display:flex;flex-wrap:wrap;align-items:center;gap:24px;background:linear-gradient(120deg,#e8f5e9,#fff4d0);border:1px solid #c6a85b"><img src="/founder-photo" alt="Tushar Patidar, founder" style="width:320px;max-width:100%;height:auto;border-radius:16px"><div style="flex:1;min-width:220px"><small style="color:#80601b;font-weight:bold">MEET OUR FOUNDER</small><h1 style="color:#145438">TUSHAR PATIDAR</h1><h3>Founder, Jay Sawariya Seth Nursery</h3><p>Growing a greener tomorrow 🌿</p></div></section><div class="hero"><h1>Grow a little happiness 🌿</h1><p>Discover indoor plants, flowering favourites and garden essentials.</p><a href="#catalogue">Explore plants →</a></div><div class="promos">{% set maxoff=plants|map(attribute='discount')|max|default(0) %}<div class="promo"><small>🌿 NURSERY SPECIAL</small><h2>{% if maxoff >= 50 %}UP TO {{maxoff}}% OFF{% else %}PLANT SALE{% endif %}</h2><p>{% if maxoff >= 50 %}On selected plants{% else %}Explore our latest plant prices{% endif %}</p><button type="button" onclick="showOffers(0)">Shop now →</button></div><div class="promo"><small>🌱 GREEN DEALS</small><h2>{% if maxoff >= 25 %}25% OFF & ABOVE{% else %}GARDEN FAVOURITES{% endif %}</h2><p>{% if maxoff >= 25 %}Discover eligible discounted plants{% else %}Find your next favourite plant{% endif %}</p><button type="button" onclick="showOffers({{25 if maxoff >= 25 else 0}})">Explore deals →</button></div></div><div class="benefits"><span>🌿 Nursery collection</span><span>📦 Order tracking</span><span>💵 Cash on delivery</span><span>💬 Customer support</span></div>{% if error %}<p class="error" role="alert">{{error}}</p>{% endif %}<div class="storetools" id="catalogue"><input id="search" placeholder="🔍 Search plants..." oninput="filterPlants()"><select aria-label="Sort products" onchange="sortPlants(this.value)"><option value="default">Featured</option><option value="low">Price: Low to High</option><option value="high">Price: High to Low</option></select></div><form method="post" action="/checkout">"""+F+"""<div class="grid">{% for product in plants %}{% set n=product.name %}{% set p=product.price*(100-product.discount)//100 %}{% set e=product.emoji %}<article class="product" data-name="{{n|lower}}" data-price="{{p}}" data-discount="{{product.discount}}" data-index="{{loop.index0}}"><div class="plant">{% if product.photo or n in photo_species %}<img src="{{product.photo or ('/plant-photo/'~product.id)}}" alt="{{n}}" loading="lazy" onerror="this.hidden=true;this.nextElementSibling.hidden=false"><span hidden>{{e}}</span>{% else %}{{e}}{% endif %}</div><h2>{{n}}</h2>{% if product.discount %}<span class="offer">{{product.discount}}% OFF</span><br><span class="oldprice">₹{{product.price}}</span>{% endif %}<strong>₹{{p}}</strong><small>Representative plant image · COD available</small>{% if not product.photo and n in photo_species %}<small><a href="https://en.wikipedia.org/wiki/{{photo_species[n]|replace(' ','_')}}" target="_blank" rel="noopener">Photo source & credits</a></small>{% endif %}{% if product.stock %}<small>In stock: {{product.stock}}</small>{% else %}<strong style="color:#b22">OUT OF STOCK</strong>{% endif %}<button class="addcart" type="button" onclick="addCart(this)" {% if not product.stock %}disabled{% endif %}>{{"🛒 Add to Cart" if product.stock else "Out of stock"}}</button><label>Quantity</label><div class="stepper"><button type="button" aria-label="Decrease quantity" onclick="stepQty(this,-1)">−</button><input aria-label="Quantity" type="number" class="qty" data-price="{{p}}" name="q{{product.id}}" min="0" max="{{[99,product.stock]|min}}" {% if not product.stock %}readonly{% endif %} value="{{values.get('q'~product.id,'0')}}" inputmode="numeric" oninput="total()"><button type="button" aria-label="Increase quantity" onclick="stepQty(this,1)">+</button></div></article>{% endfor %}</div><div class="cart" id="cart" hidden><button type="button" class="cartclose" onclick="toggleCart()">✕</button><details id="cartpanel" open><summary>🛒 Shopping cart · <span id="summary"></span></summary><div id="cartitems" class="cartdetails"></div><p id="breakdown"></p></details><button type="button" class="checkoutbtn" onclick="openCheckout()">Proceed to Checkout →</button></div></form><script>function toggleCart(){let c=document.getElementById("cart");c.hidden=!c.hidden}if(location.hash==="#cart")document.getElementById("cart").hidden=false;function openCheckout(){if(![...document.querySelectorAll(".qty")].some(x=>Number(x.value)>0)){alert("Add a plant to your cart first.");return}document.querySelector('form[action="/checkout"]').requestSubmit()}function addCart(b){let x=b.closest("article").querySelector(".qty");x.value=Math.min(Number(x.max),(Number(x.value)||0)+1);total();b.textContent="✓ Added to Cart";setTimeout(()=>b.textContent="🛒 Add to Cart",900)}function sortPlants(v){let grid=document.querySelector(".grid");let cards=[...grid.querySelectorAll(".product")];cards.sort((a,b)=>v==="low"?a.dataset.price-b.dataset.price:v==="high"?b.dataset.price-a.dataset.price:a.dataset.index-b.dataset.index);cards.forEach(c=>grid.append(c))}function showOffers(min){document.getElementById("search").value="";document.querySelectorAll(".product").forEach(x=>x.hidden=Number(x.dataset.discount)<min);document.getElementById("catalogue").scrollIntoView({behavior:"smooth"})}function filterPlants(){let q=document.getElementById('search').value.toLowerCase();document.querySelectorAll('.product').forEach(x=>x.hidden=!x.dataset.name.includes(q))}function stepQty(b,d){let x=b.parentElement.querySelector('input');x.value=Math.max(0,Math.min(Number(x.max),(Number(x.value)||0)+d));total()}function total(){let n=0,s=0,box=document.getElementById('cartitems');box.replaceChildren();document.querySelectorAll('.qty').forEach(x=>{let q=Number(x.value)||0;n+=q;s+=q*Number(x.dataset.price);if(q>0){let row=document.createElement('div');row.className='cartline';let label=document.createElement('span');label.textContent=x.closest('article').querySelector('h2').textContent+' × '+q;let amount=document.createElement('span');amount.textContent='₹'+(q*Number(x.dataset.price));let remove=document.createElement('button');remove.type='button';remove.textContent='Remove';remove.onclick=()=>{x.value=0;total()};row.append(label,amount,remove);box.append(row)}});if(!n)box.textContent='Your cart is empty';document.getElementById('topcount').textContent=n;document.getElementById('summary').textContent=n+' plants · ₹'+(s+Math.round(s*{{rate}})/100+(n?2:0)).toFixed(2);document.getElementById('breakdown').textContent='Subtotal ₹'+s.toFixed(2)+' · GST ₹'+(s*{{rate}}/100).toFixed(2)+' · Platform fee ₹'+(n?'2.00':'0.00')+' · COD';(document.getElementById('checkouttotal')||document.createElement('span')).textContent=document.getElementById('breakdown').textContent+' · Total ₹'+(s+Math.round(s*{{rate}})/100+(n?2:0)).toFixed(2)}total();let timer;function lookupPin(){clearTimeout(timer);let p=document.getElementById('pin').value;if(!/^[1-9][0-9]{5}$/.test(p))return;timer=setTimeout(async()=>{let msg=document.getElementById('pinstatus');msg.textContent='Looking up PIN…';try{let r=await fetch('/pin/'+p);let d=await r.json();if(document.getElementById('pin').value!==p)return;if(!r.ok)throw Error();for(let k of ['city','district','state'])document.getElementById(k).value=d[k];msg.textContent='PIN found. Please confirm your city and state.'}catch(e){msg.textContent='PIN lookup unavailable. Please enter city, district and state manually.'}},300)}</script>""",plants=catalogue(),photo_species=PHOTO_SPECIES,rate=gst(),error=error,values=values or {})
@app.route("/checkout",methods=["GET","POST"])
def checkout():
 if request.method=="POST":
  try:cart={str(p["id"]):int(request.form.get("q"+str(p["id"]),0)) for p in catalogue()}
  except ValueError:abort(400)
  session["checkout_cart"]={k:v for k,v in cart.items() if 0<v<=99}
  return redirect("/checkout")
 return checkout_page()
def checkout_page(error="",values=None):
 cart=session.get("checkout_cart",{})
 products=catalogue()
 selected=[(p,cart.get(str(p["id"]),0),(p["price"]*(100-p["discount"])//100)) for p in products if cart.get(str(p["id"]),0)>0]
 if not selected:return redirect("/")
 customer=None
 if session.get("customer_id"):
  with db() as c:customer=c.execute("SELECT phone,saved_address FROM customers WHERE id=?",(session["customer_id"],)).fetchone()
 saved=customer["saved_address"] if customer else {}
 values=dict(values) if values is not None else dict(saved or {})
 if customer:values["phone"]=customer["phone"]
 subtotal=sum(q*price for p,q,price in selected)
 rate=gst()
 tax=(subtotal*100*rate+50)//100/100
 return page("""<style>.premium-checkout{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:24px;align-items:start}.premium-checkout section{background:#fff;border:1px solid #dce5df;box-shadow:0 12px 36px #123b2310;padding:28px}.premium-checkout label{display:block;font-size:13px;font-weight:650;color:#375747}.premium-checkout input{padding:14px;background:#f8faf9;border:1px solid #d6e1d9;border-radius:10px}.premium-checkout input:focus{outline:2px solid #239568}.checkout-fields{display:grid;grid-template-columns:1fr 1fr;gap:12px}.checkout-fields .wide{grid-column:1/-1}.summary-sticky{position:sticky;top:20px}.checkout-line{display:flex;justify-content:space-between;gap:12px;padding:14px 0;border-bottom:1px solid #edf0ed}.premium-pay{background:#eaf6ee;padding:18px;border-radius:12px}.premium-checkout button{width:100%;padding:17px;border:0;border-radius:12px;background:#145c40}.premium-checkout input[type=checkbox]{width:auto}@media(max-width:720px){.premium-checkout{grid-template-columns:1fr}.checkout-fields{grid-template-columns:1fr}.summary-sticky{position:static}}</style><p><a href="/">← Back to shopping</a></p><p style="letter-spacing:2px;font-size:12px;color:#65816f">BAG &nbsp; / &nbsp; <b>DELIVERY & PAYMENT</b> &nbsp; / &nbsp; CONFIRMATION</p><h1 style="font-size:36px;margin-bottom:4px">Secure checkout</h1><p>Fresh plants, delivered to your doorstep.</p>{% if error %}<section style="color:#a22">{{error}}</section>{% endif %}<form method="post" action="/order">"""+F+"""{% for p,q,price in selected %}<input type="hidden" name="q{{p.id}}" value="{{q}}">{% endfor %}<div class="premium-checkout"><div><section><h2>01 · Contact details</h2>{% if customer %}<p>Signed in · {{customer.phone}}</p>{% else %}<p>Guest checkout · <a href="/account">Sign in to save your address</a></p>{% endif %}<div class="checkout-fields">{% for key,label in [('name','Full name'),('phone','Mobile number'),('email','Email address')] %}<label class="{{'wide' if key=='email' else ''}}">{{label}}<input name="{{key}}" value="{{values.get(key,'')}}" required maxlength="254" {% if key=='email' %}type="email"{% elif key=='phone' %}type="tel" {% if customer %}readonly{% endif %}{% endif %}></label>{% endfor %}</div></section><section><h2>02 · Delivery address</h2>{% if saved %}<p style="color:#187348">✓ Saved address loaded. You can edit it below.</p>{% endif %}<div class="checkout-fields">{% for key,label in [('pin','PIN code'),('city','City / Town'),('line1','House / Flat / Street'),('line2','Area / Locality (optional)'),('landmark','Landmark (optional)'),('district','District'),('state','State')] %}<label class="{{'wide' if key in ['line1','line2','landmark'] else ''}}">{{label}}<input id="{{key}}" name="{{key}}" value="{{values.get(key,'')}}" maxlength="200" {% if key not in ['line2','landmark'] %}required{% endif %} {% if key=='pin' %}pattern="[1-9][0-9]{5}" inputmode="numeric" maxlength="6" oninput="fillPin(this.value)"{% endif %}></label>{% endfor %}</div><p id="pinmessage"></p>{% if customer %}<label><input type="checkbox" name="save_address" value="1" checked> Save this address to my account for future orders</label>{% endif %}</section><section><h2>03 · Payment method</h2><div class="premium-pay"><label><input style="width:auto" type="radio" name="payment_method" value="COD" checked onchange="paymentMode()"> Cash on delivery</label><label><input style="width:auto" type="radio" name="payment_method" value="UPI" onchange="paymentMode()"> UPI / PhonePe</label><div id="upi-panel" hidden><p>Scan to pay exactly <strong>₹{{\'%.2f\'|format(subtotal+tax+2)}}</strong></p><img src="/upi-qr" alt="UPI payment QR" style="width:240px;max-width:100%;background:white"><p>Payee: Tushar Patidar · Verify in your UPI app.</p><label>12-digit UTR / bank reference<input id="utr" name="utr" pattern="[0-9]{12}" maxlength="12" inputmode="numeric" disabled></label><p>Payment will be manually verified by admin. Keep your bank receipt.</p></div></div></section></div><section class="summary-sticky"><h2>Order summary</h2>{% for p,q,price in selected %}<div class="checkout-line"><span>{{p.name}} × {{q}}{% if q>p.stock %}<br><strong style="color:#a22">Insufficient stock</strong>{% endif %}</span><strong>₹{{price*q}}</strong></div>{% endfor %}<div class="checkout-line">Subtotal <b>₹{{subtotal}}</b></div><div class="checkout-line">GST ({{rate}}%) <b>₹{{'%.2f'|format(tax)}}</b></div><div class="checkout-line">Platform fee <b>₹2.00</b></div><h2>Total ₹{{'%.2f'|format(subtotal+tax+2)}}</h2><button type="submit">Place order →</button><p style="font-size:12px;color:#65816f">Your delivery details are stored securely. Stock is confirmed when you place your order.</p></section></div></form><script>function paymentMode(){let upi=document.querySelector(\'input[name="payment_method"]:checked\').value==="UPI";document.getElementById("upi-panel").hidden=!upi;let u=document.getElementById("utr");u.disabled=!upi;u.required=upi}async function fillPin(v){if(!/^[1-9][0-9]{5}$/.test(v))return;try{let r=await fetch('/pin/'+v);let d=await r.json();if(document.getElementById('pin').value!==v)return;for(let k of ['city','district','state'])if(d[k])document.getElementById(k).value=d[k];document.getElementById('pinmessage').textContent=d.error||''}catch(e){}}</script>""",selected=selected,customer=customer,saved=saved,values=values,subtotal=subtotal,tax=tax,rate=rate,error=error)
@app.get("/upi-qr")
def upi_qr():
 import qrcode,io
 from flask import Response
 from qrcode.image.svg import SvgPathImage
 img=qrcode.make("upi://pay?pa=7024060306-6@ybl&pn=Tushar%20%20Patidar&mc=0000&mode=02&purpose=00",image_factory=SvgPathImage)
 buf=io.BytesIO();img.save(buf)
 return Response(buf.getvalue(),mimetype="image/svg+xml")
@app.post("/order")
def order():
 products=catalogue()
 try:qs=[int(request.form.get("q"+str(x["id"]),0)) for x in products]
 except ValueError:return checkout_page("Enter a valid whole-number quantity.",request.form),400
 method=request.form.get("payment_method","COD")
 utr=request.form.get("utr","").strip() if method=="UPI" else None
 if method not in ("COD","UPI") or (method=="UPI" and not re.fullmatch(r"[0-9]{12}",utr or "")):return checkout_page("Enter a valid 12-digit UTR for UPI payment.",request.form),400
 n=request.form.get("name","").strip()
 email=request.form.get("email","").strip()
 if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email) or len(email)>254:return checkout_page("Enter a valid email address.",request.form),400
 p=re.sub(r"[^0-9]","",request.form.get("phone",""))
 if len(p)==12 and p.startswith("91"):p=p[2:]
 fields={k:request.form.get(k,"").strip() for k in ("line1","line2","landmark","pin","city","district","state")}
 if not any(qs) or any(q<0 or q>99 for q in qs):return checkout_page("Select at least one plant with quantity between 1 and 99.",request.form),400
 if not n or not re.fullmatch(r"[0-9]{10}",p):return checkout_page("Enter your name and valid 10-digit mobile number.",request.form),400
 if not all(fields[k] for k in ("line1","city","district","state")) or not re.fullmatch(r"[1-9][0-9]{5}",fields["pin"]):return checkout_page("Complete address line 1, city, district, state and valid six-digit PIN.",request.form),400
 a=", ".join(v for v in fields.values() if v)+", India"
 items=[(x["name"],q,(x["price"]*(100-x["discount"])//100)*100) for x,q in zip(products,qs) if q]; sub=sum(q*r for _,q,r in items); tax=(sub*gst()+50)//100; token=secrets.token_urlsafe(24)
 with db() as c:
  c.execute("BEGIN IMMEDIATE")
  if utr and c.execute("SELECT id FROM orders WHERE utr=?",(utr,)).fetchone():abort(409,description="UTR already submitted. Contact support.")
  for x,q in zip(products,qs):
   if q and c.execute("UPDATE catalogue SET stock=stock-? WHERE id=? AND stock>=?",(q,x["id"],q)).rowcount!=1:abort(409,description="Insufficient stock. Refresh the shop and adjust your cart.")
  oid=c.execute("SELECT COALESCE(MAX(id),999)+1 FROM orders").fetchone()[0]
  if oid>9999:abort(409)
  c.execute("INSERT INTO orders(id,name,phone,address,items,subtotal,tax,token,email,platform_fee,stock_items,payment_method,utr,payment_review) VALUES(?,?,?,?,?,?,?,?,?,?,?::jsonb,?,?,?)",(oid,n,p,a,json.dumps(items),sub,tax,token,email,200,json.dumps([{"id":x["id"],"qty":q} for x,q in zip(products,qs) if q]),method,utr,"Pending verification" if method=="UPI" else "Not applicable"))
 with db() as c:
  if session.get("customer_id") and c.execute("SELECT id FROM customers WHERE id=? AND phone=?",(session["customer_id"],p)).fetchone():
   c.execute("UPDATE orders SET customer_id=? WHERE id=?",(session["customer_id"],oid))
   if request.form.get("save_address")=="1":c.execute("UPDATE customers SET saved_address=?::jsonb WHERE id=?",(json.dumps(dict(fields,name=n,email=email,phone=p)),session["customer_id"]))
 status=send_confirmation(email,n,oid,items,sub,tax,token,200) if method=="COD" else "Manual payment review pending"
 with db() as c:c.execute("UPDATE orders SET email_status=? WHERE id=?",(status,oid))
 session.pop("checkout_cart",None)
 return redirect("/invoice/"+token)
def send_confirmation(email,name,oid,items,sub,tax,token,fee):
 from urllib.request import Request, urlopen
 key=os.environ.get("BREVO_API_KEY")
 sender=os.environ.get("BREVO_SENDER_EMAIL")
 if not key or not sender:return "Not configured"
 body=f"Dear {name}, your COD order #{oid} is confirmed.\n"+"\n".join(f"{n} x {q}: INR {q*r/100:.2f}" for n,q,r in items)+f"\nSubtotal INR {sub/100:.2f}\nGST INR {tax/100:.2f}\nPlatform fee INR {fee/100:.2f}\nTotal INR {(sub+tax+fee)/100:.2f}\nPayment: Cash on delivery (unpaid)\nInvoice: https://jay-sawariya-seth-nursery.onrender.com/invoice/{token}\nSupport: {EMAIL}"
 payload={"sender":{"name":"JAY SAWARIYA SETH PLANT SERIVE","email":sender},"to":[{"email":email}],"subject":f"Order #{oid} confirmed","textContent":body}
 try:
  req=Request("https://api.brevo.com/v3/smtp/email",data=json.dumps(payload).encode(),headers={"api-key":key,"Content-Type":"application/json","Accept":"application/json"},method="POST")
  with urlopen(req,timeout=10) as response:
   if response.status==201:return "Accepted by email provider"
  return "Failed"
 except Exception as exc:
  app.logger.warning("Brevo email failed: %s",getattr(exc,"code",type(exc).__name__))
  return "Failed"

@app.route("/account",methods=["GET","POST"])
def account():
 error=""
 if request.method=="POST":
  phone=re.sub(r"[^0-9]","",request.form.get("phone",""))
  if len(phone)==12 and phone.startswith("91"):phone=phone[2:]
  pw=request.form.get("password","")
  mode=request.form.get("mode")
  if not re.fullmatch(r"[0-9]{10}",phone) or not 10<=len(pw)<=128:error="Enter a valid mobile number and password of 10 to 128 characters."
  else:
   with db() as c:
    customer=c.execute("SELECT * FROM customers WHERE phone=?",(phone,)).fetchone()
    if mode=="register":
     if customer:error="Account already exists. Sign in or contact support."
     else:
      try:
       cid=c.execute("INSERT INTO customers(phone,password) VALUES(?,?) RETURNING id",(phone,generate_password_hash(pw))).fetchone()[0]
       cart=session.get("checkout_cart");session.clear();session["checkout_cart"]=cart or {};session["customer_id"]=cid;return redirect("/checkout" if cart else "/account")
      except psycopg.IntegrityError:error="Account already exists."
    elif customer and check_password_hash(customer["password"],pw):
     cart=session.get("checkout_cart");session.clear();session["checkout_cart"]=cart or {};session["customer_id"]=customer["id"];return redirect("/checkout" if cart else "/account")
    else:error="Invalid login details."
 if not session.get("customer_id"):
  return page("""<section style="max-width:480px;margin:auto"><h1>Welcome to your nursery account 🌿</h1><p>Sign in or create an account with your mobile number.</p>{% if error %}<p class="error">{{error}}</p>{% endif %}<form method="post">"""+F+"""<label>Mobile number<input name="phone" type="tel" required autocomplete="tel"></label><label>Password<input name="password" type="password" required minlength="10" maxlength="128"></label><button name="mode" value="login">Sign in</button> <button name="mode" value="register">Create account</button></form><p>Orders placed while signed in appear automatically. For earlier orders, contact support for ownership verification.</p></section>""",error=error)
 with db() as c:
  customer=c.execute("SELECT * FROM customers WHERE id=?",(session["customer_id"],)).fetchone()
  orders=c.execute("SELECT * FROM orders WHERE customer_id=? ORDER BY id DESC",(session["customer_id"],)).fetchall()
 if not customer:session.clear();return redirect("/account")
 return page("""<section><h1>My Account 🌿</h1><p>Mobile: {{customer.phone}}</p><form method="post" action="/customer-logout">"""+F+"""<button>Logout</button></form><a href="/">Continue shopping</a> · <a href="/support">Support</a><h2>My Orders ({{orders|length}})</h2>{% for o in orders %}<article><h3>Order #{{o.id}} · {{o.status}}</h3><p>{{o.created}} UTC · ₹{{"%.2f"|format((o.subtotal+o.tax+o.platform_fee)/100)}}</p><p>Tracking reference: NURSERY-{{o.id}}</p><p>Courier ID: {{o.courier_tracking or 'Not assigned yet'}}</p><p>COD · {{'Paid' if o.paid else 'Unpaid'}}</p><a href="/invoice/{{o.token}}">View / print invoice</a> · <a href="/track">Track order</a>{% if o.cancellation_reason %}<p>Cancellation reason: {{o.cancellation_reason}}</p>{% endif %}{% if o.status in ["Received","Pending","Confirmed","Waiting for Pickup"] %}<form method="post" action="/cancel-order/{{o.id}}" onsubmit="return confirm(\'Cancel this order?\')">"""+F+"""<label>Cancellation reason<textarea name="reason" required minlength="3" maxlength="500" placeholder="Why do you want to cancel?"></textarea></label><button style="background:#a22">Cancel order</button></form>{% endif %}</article>{% else %}<p>No linked orders yet.</p>{% endfor %}</section>""",customer=customer,orders=orders)
@app.post("/cancel-order/<int:oid>")
def cancel_order(oid):
 if not session.get("customer_id"):abort(403)
 reason=request.form.get("reason","").strip()
 if not 3<=len(reason)<=500:abort(400)
 with db() as c:
  result=c.execute("UPDATE orders SET status='Cancelled',cancellation_reason=? WHERE id=? AND customer_id=? AND status IN ('Received','Pending','Confirmed','Waiting for Pickup')",(reason,oid,session["customer_id"]))
  if result.rowcount!=1:abort(409)
 return redirect("/account")
@app.post("/customer-logout")
def customer_logout():
 session.clear();return redirect("/account")
@app.route("/track",methods=["GET","POST"])
def track():
 o=None; error=""
 if request.method=="POST":
  oid=request.form.get("oid","").strip()
  phone=re.sub(r"[^0-9]","",request.form.get("phone",""))
  if len(phone)==12 and phone.startswith("91"):phone=phone[2:]
  with db() as c:o=c.execute("SELECT * FROM orders WHERE id=? AND phone=?",(oid,phone)).fetchone()
  if not o:error="No matching order. Check your order ID and registered mobile number."
 return page("""<section><h1>Track your order</h1><p>Enter your order ID and registered mobile number.</p><form method="post">"""+F+"""<label>Order ID<input name="oid" required inputmode="numeric" pattern="[0-9]{4}" placeholder="1001"></label><label>Registered mobile<input name="phone" required type="tel"></label><button>Track order</button></form>{% if error %}<p class="error">{{error}}</p>{% endif %}{% if o %}<h2>Order #{{o.id}}</h2><p>Tracking reference: NURSERY-{{o.id}}</p><h3>Current status: {{o.status}}</h3>{% if o.status=='Cancelled' %}<p>Order cancelled.</p>{% else %}<div style="display:flex;flex-wrap:wrap;gap:10px">{% for step in ['Received','Pending','Waiting for Pickup','Dispatched','Delivered'] %}<span style="padding:12px;border-radius:12px;background:{{'#d4f5dc' if loop.index0 <= stage else '#eee'}}">{{'✓' if loop.index0 <= stage else '○'}} {{step}}</span>{% endfor %}</div>{% endif %}<p>Courier tracking ID: {{o.courier_tracking or 'Not assigned yet'}}</p><p>Payment: COD · {{'Paid' if o.paid else 'Unpaid'}}</p><a href="/invoice/{{o.token}}">View invoice</a>{% endif %}</section>""",o=o,error=error,stage=["Received","Pending","Waiting for Pickup","Dispatched","Delivered"].index({"Confirmed":"Pending","Shipped":"Dispatched"}.get(o["status"],o["status"])) if o and o["status"]!="Cancelled" else -1)
@app.get("/invoice/<token>")
def invoice(token):
 with db() as c:o=c.execute("SELECT * FROM orders WHERE token=?",(token,)).fetchone()
 if not o:abort(404)
 return page('<section><h1>Order invoice #{{o.id}}</h1><p>{{o.created}} UTC · {{o.status}}</p><p>{{o.name}} · {{o.phone}}<br>{{o.email}}<br>{{o.address}}</p><table><tr><th>Plant</th><th>Qty</th><th>Rate</th><th>Amount</th></tr>{% for n,q,r in items %}<tr><td>{{n}}</td><td>{{q}}</td><td>₹{{"%.2f"|format(r/100)}}</td><td>₹{{"%.2f"|format(q*r/100)}}</td></tr>{% endfor %}</table><p>Subtotal ₹{{"%.2f"|format(o.subtotal/100)}}</p><p>GST ₹{{"%.2f"|format(o.tax/100)}}</p><p>Platform fee ₹{{"%.2f"|format(o.platform_fee/100)}}</p><h2>Total ₹{{"%.2f"|format((o.subtotal+o.tax+o.platform_fee)/100)}}</h2><p>{{o.payment_method}} · {{"Paid" if o.paid else (o.payment_review if o.payment_method=="UPI" else "Unpaid")}}</p><p>Support: '+EMAIL+'</p><button onclick="print()">Print / Save PDF</button><p>Confirmation email: {{o.email_status}}</p><p>Tracking reference: NURSERY-{{o.id}}</p><p>Courier tracking ID: {{o.courier_tracking or "Not assigned yet"}}</p><a href="/track">Track order</a><p>Save this private invoice link.</p></section>',o=o,items=json.loads(o["items"]))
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
  configured=os.environ.get("ADMIN_PASSWORD")
  supplied=request.form.get("password","")
  valid=(len(configured)>=12 and hmac.compare_digest(configured.encode("utf-8"),supplied.encode("utf-8"))) if configured else bool(r and check_password_hash(r[0],supplied))
  if request.form.get("username","").strip()=="admin" and valid:session["admin"]=True;return redirect("/admin")
  return page('<section><h2>Login unsuccessful</h2><p>Check your username and password and try again.</p><a href="/admin">Back to login</a></section>'),403
 if not session.get("admin"):return page('<section><h1>Admin login</h1><form method="post">'+F+'<input required name="username" placeholder="Username"><input required type="password" name="password" placeholder="Password"><button>Login</button></form></section>')
 with db() as c:orders=c.execute("SELECT * FROM orders ORDER BY id DESC").fetchall();tickets=c.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
 view=request.args.get("view","home")
 groups={"received":("Received",),"pending":("Pending","Confirmed"),"pickup":("Waiting for Pickup",),"dispatched":("Dispatched","Shipped"),"delivered":("Delivered",),"cancelled":("Cancelled",)}
 ticketgroups={"ticket_pending":("Pending","In Progress"),"ticket_solved":("Resolved","Closed")}
 products=catalogue()
 menus=[("products","Listed products",len(products)),("orders","All orders",len(orders))]+[(k,k.replace("pickup","Waiting for pickup").title(),sum(o["status"] in v for o in orders)) for k,v in groups.items()]+[("tickets","Tickets raised",len(tickets)),("ticket_pending","Pending tickets",sum(t["status"] in ticketgroups["ticket_pending"] for t in tickets)),("ticket_solved","Solved tickets",sum(t["status"] in ticketgroups["ticket_solved"] for t in tickets)),("payments","UPI payment verification",sum(o["payment_method"]=="UPI" and o["payment_review"]=="Pending verification" for o in orders)),("settings","GST settings","⚙")]
 if view in groups:orders=[o for o in orders if o["status"] in groups[view]]
 if view in ticketgroups:tickets=[t for t in tickets if t["status"] in ticketgroups[view]]
 return page('<style>.adminnav{display:flex;flex-wrap:wrap;gap:8px}.adminnav a{padding:10px 14px;border:1px solid #cbded1;border-radius:9px;text-decoration:none;background:white}.adminnav a.active{background:#176344;color:white}.adminnav small{margin-left:6px}.adminproduct{border:1px solid #dbe5d9;border-radius:14px;padding:16px;margin:12px 0;background:#fff}.adminproduct summary{cursor:pointer;font-weight:700;padding:8px}.adminfields{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}.adminfields label{font-size:14px;font-weight:600}.savestatus{display:inline-block;margin-left:12px;font-weight:600}.adminproduct button{min-width:150px}.adminproduct[hidden]{display:none}</style><section><h1>Admin dashboard</h1><div class="adminnav"><a href="/admin">Overview</a>{% for key,label,count in menus %}<a class="{{"active" if view==key else ""}}" href="/admin?view={{key}}">{{label}} <small>{{count}}</small></a>{% endfor %}</div><form method="post" action="/logout">'+F+'<button>Logout</button></form></section>{% if view=="payments" %}<h2>UPI payment verification</h2>{% for o in orders if o.payment_method=="UPI" %}<article><h3>Order #{{o.id}} · {{o.payment_review}}</h3><p>UTR: {{o.utr}} · Amount ₹{{"%.2f"|format((o.subtotal+o.tax+o.platform_fee)/100)}}</p><p>{{o.name}} · {{o.status}}</p>{% if o.payment_review=="Pending verification" %}<form method="post" action="/verify-upi">'+F+'<input type="hidden" name="id" value="{{o.id}}"><button name="decision" value="Verified">Confirm actual bank credit</button><button name="decision" value="Rejected">Reject payment</button></form>{% endif %}</article>{% else %}<p>No UPI payments yet.</p>{% endfor %}{% elif view=="settings" %}<form method="post" action="/update">'+F+'<input type="hidden" name="kind" value="gst"><select name="status"><option value="0">0%</option><option value="18" {% if rate==18 %}selected{% endif %}>18%</option></select><button>Save verified GST rate</button></form>{% elif view=="products" %}<h2>Plant & offer management</h2><section><details><summary style="cursor:pointer;font-weight:bold">+ Add new plant</summary><form method="post" action="/catalogue-admin">'+F+'<input name="name" required placeholder="Plant name"><input name="price" type="number" min="1" max="1000000" required placeholder="Price in rupees"><input name="photo" type="url" placeholder="Plant photo HTTPS URL"><input name="emoji" placeholder="Plant emoji" value="🌿"><input name="discount" type="number" min="0" max="99" value="0"><label>Available stock<input name="stock" type="number" min="0" max="1000000" required value="0"></label><button>Add plant</button></form></details></section><input id="adminsearch" placeholder="Search plants by name" oninput="filterAdminPlants(this.value)"><section>{% for p in products %}<details class="adminproduct" data-name="{{p.name|lower}}"><summary>{{p.emoji}} <span class="plantname">{{p.name}}</span> · <span class="plantstats">₹{{p.price}} · {{p.discount}}% off · Stock {{p.stock}}</span></summary><form class="quick-save" method="post" action="/catalogue-admin">'+F+'<input type="hidden" name="id" value="{{p.id}}"><div class="adminfields"><label>Plant<input name="name" required value="{{p.name}}"></label><label>Price ₹<input name="price" type="number" min="1" max="1000000" required value="{{p.price}}"></label><label>Discount %<input name="discount" type="number" min="0" max="99" value="{{p.discount}}"></label><input name="photo" type="url" placeholder="Plant photo HTTPS URL" value="{{p.photo or ""}}"><input name="emoji" value="{{p.emoji}}"><label>Available stock<input name="stock" type="number" min="0" max="1000000" required value="{{p.stock}}"></label></div><button>Save &amp; Update</button><span class="savestatus" role="status"></span></form></details>{% endfor %}</section>{% elif view in orderviews %}<h2>Orders ({{orders|length}})</h2>{% for o in orders %}<article>#{{o.id}} · {{o.name}} · {{o.phone}}<p>{{o.address}}</p><p>Status: {{o.status}}</p>{% if o.cancellation_reason %}<p>Cancellation reason: {{o.cancellation_reason}}</p>{% endif %}<a href="/invoice/{{o.token}}">Invoice</a><form method="post" action="/update">'+F+'<input type="hidden" name="kind" value="order"><input type="hidden" name="id" value="{{o.id}}"><select name="status" {% if o.status=="Cancelled" %}disabled{% endif %}>{% for s in ["Received","Pending","Confirmed","Waiting for Pickup","Dispatched","Shipped","Delivered","Cancelled"] %}<option {% if s==o.status %}selected{% endif %}>{{s}}</option>{% endfor %}</select><label>Courier tracking ID<input name="courier_tracking" maxlength="100" value="{{o.courier_tracking or ""}}"></label><label><input style="width:auto" type="checkbox" name="paid" {% if o.paid %}checked{% endif %}>COD received</label>{% if o.status!="Cancelled" %}<button>Update</button>{% endif %}</form></article>{% endfor %}{% elif view in ticketviews %}<h2>Tickets ({{tickets|length}})</h2>{% for t in tickets %}<article>TKT-{{t.id}} · {{t.email}} · {{t.issue}}<p>{{t.message}}</p><form method="post" action="/update">'+F+'<input type="hidden" name="kind" value="ticket"><input type="hidden" name="id" value="{{t.id}}"><select name="status">{% for s in ["Pending","In Progress","Resolved","Closed"] %}<option {% if s==t.status %}selected{% endif %}>{{s}}</option>{% endfor %}</select><textarea name="reply">{{t.reply}}</textarea><button>Save reply</button></form></article>{% endfor %}{% endif %}<script>function filterAdminPlants(v){document.querySelectorAll(".adminproduct").forEach(x=>x.hidden=!x.dataset.name.includes(v.toLowerCase()))}document.querySelectorAll(".quick-save").forEach(f=>f.addEventListener("submit",async e=>{e.preventDefault();const b=f.querySelector("button"),m=f.querySelector(".savestatus"),d=new FormData(f);b.disabled=true;m.textContent="Saving…";try{const r=await fetch(f.action,{method:"POST",body:d,headers:{"Accept":"application/json"}});if(!r.ok||!(await r.json()).ok)throw Error();m.textContent="✓ Successfully updated";m.style.color="#176344";const p=f.closest(".adminproduct");p.dataset.name=String(d.get("name")).toLowerCase();p.querySelector(".plantname").textContent=d.get("name");p.querySelector(".plantstats").textContent="₹"+d.get("price")+" · "+d.get("discount")+"% off · Stock "+d.get("stock")}catch(e){m.textContent="Save failed. Please retry.";m.style.color="#a22"}finally{b.disabled=false}}));</script>',orders=orders,tickets=tickets,rate=gst(),products=products,menus=menus,view=view,orderviews=["orders"]+list(groups),ticketviews=["tickets"]+list(ticketgroups))
@app.post("/catalogue-admin")
def catalogue_admin():
 if not session.get("admin"):abort(403)
 photo=request.form.get("photo","").strip()[:2000]
 if photo and not photo.startswith("https://"):abort(400)
 name=request.form.get("name","").strip()[:100]
 emoji=request.form.get("emoji","🌿").strip()[:12] or "🌿"
 try:price=int(request.form["price"]);discount=int(request.form["discount"]);stock=int(request.form["stock"])
 except (ValueError,KeyError):abort(400)
 if not name or not 1<=price<=1000000 or not 0<=discount<=99 or not 0<=stock<=1000000:abort(400)
 with db() as c:
  if request.form.get("id"):c.execute("UPDATE catalogue SET name=?,price=?,emoji=?,discount=?,photo=?,stock=? WHERE id=?",(name,price,emoji,discount,photo,stock,request.form["id"]))
  else:c.execute("INSERT INTO catalogue(name,price,emoji,discount,photo,stock) VALUES(?,?,?,?,?,?)",(name,price,emoji,discount,photo,stock))
 if request.headers.get("Accept")=="application/json":return jsonify(ok=True)
 return redirect("/admin?view=products")
@app.post("/verify-upi")
def verify_upi():
 if not session.get("admin"):abort(403)
 decision=request.form.get("decision")
 if decision not in ("Verified","Rejected"):abort(400)
 with db() as c:
  c.execute("UPDATE orders SET payment_review=?,paid=? WHERE id=? AND payment_method='UPI' AND payment_review='Pending verification'",(decision,int(decision=="Verified"),request.form["id"]))
 return redirect("/admin?view=payments")
@app.post("/update")
def update():
 if not session.get("admin"):abort(403)
 k,s,i=request.form["kind"],request.form["status"],request.form.get("id")
 with db() as c:
  if k=="gst" and s in ("0","18"):c.execute("UPDATE settings SET v=? WHERE k='gst'",(s,))
  elif k=="order" and s in ["Received","Pending","Confirmed","Waiting for Pickup","Dispatched","Shipped","Delivered","Cancelled"]:c.execute("UPDATE orders SET status=?,paid=CASE WHEN payment_method=\'UPI\' THEN paid ELSE ? END,courier_tracking=? WHERE id=? AND (payment_method<>\'UPI\' OR paid=1 OR ? NOT IN (\'Dispatched\',\'Shipped\',\'Delivered\')) AND status<>\'Cancelled\' AND (status NOT IN (\'Dispatched\',\'Shipped\',\'Delivered\') OR ? IN (\'Dispatched\',\'Shipped\',\'Delivered\'))",(s,int("paid" in request.form),request.form.get("courier_tracking","").strip()[:100],i,s,s))
  elif k=="ticket" and s in ("Pending","In Progress","Resolved","Closed"):c.execute("UPDATE tickets SET status=?,reply=? WHERE id=?",(s,request.form.get("reply",""),i))
  else:abort(400)
 return redirect("/admin?view="+{"order":"orders","ticket":"tickets","gst":"settings"}.get(k,"home"))
@app.post("/logout")
def logout():
 session.clear();return redirect("/")
@app.errorhandler(403)
def forbidden(e):
 return page('<section><h2>Session expired or access denied</h2><p>Open the form again and retry.</p><a href="/">Shop</a> · <a href="/admin">Admin login</a></section>'),403
if __name__=="__main__":
 app.run(host="0.0.0.0",port=int(os.environ.get("PORT","5000")))
