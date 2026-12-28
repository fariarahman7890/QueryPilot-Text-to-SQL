import os, random, sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from time import perf_counter

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, create_engine, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

APP_URL=os.getenv("DATABASE_URL","postgresql+psycopg://querypilot_app:querypilot_app@localhost:5432/querypilot")
READ_URL=os.getenv("ANALYTICS_DATABASE_URL","postgresql+psycopg://querypilot_reader:querypilot_reader@localhost:5432/querypilot")
SECRET=os.environ["JWT_SECRET_KEY"]
if len(SECRET)<32 or SECRET.startswith("replace-with"):
    raise RuntimeError("Set a fresh JWT_SECRET_KEY of at least 32 characters")
engine=create_engine(APP_URL,pool_pre_ping=True)
reader=create_engine(READ_URL,pool_pre_ping=True)
Session=sessionmaker(bind=engine,autoflush=False)
hasher=PasswordHasher()
oauth=OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__="users"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    email:Mapped[str]=mapped_column(String(255),unique=True,index=True)
    password_hash:Mapped[str]=mapped_column(String(512))
    role:Mapped[str]=mapped_column(String(20),default="viewer")
    active:Mapped[bool]=mapped_column(Boolean,default=True)
class Customer(Base):
    __tablename__="customers"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    name:Mapped[str]=mapped_column(String(100))
    region:Mapped[str]=mapped_column(String(30))
    segment:Mapped[str]=mapped_column(String(30))
class Product(Base):
    __tablename__="products"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    name:Mapped[str]=mapped_column(String(100))
    category:Mapped[str]=mapped_column(String(40))
    price:Mapped[float]=mapped_column(Numeric(12,2))
class Order(Base):
    __tablename__="orders"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    customer_id:Mapped[int]=mapped_column(ForeignKey("customers.id"))
    order_date:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    status:Mapped[str]=mapped_column(String(20))
class Item(Base):
    __tablename__="order_items"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    order_id:Mapped[int]=mapped_column(ForeignKey("orders.id"))
    product_id:Mapped[int]=mapped_column(ForeignKey("products.id"))
    quantity:Mapped[int]=mapped_column(Integer)
    unit_price:Mapped[float]=mapped_column(Numeric(12,2))
class Audit(Base):
    __tablename__="query_audit"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
    question:Mapped[str]=mapped_column(String(300))
    query_key:Mapped[str]=mapped_column(String(60))
    duration_ms:Mapped[float]=mapped_column(Numeric(12,3))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())

class Login(BaseModel):
    email:EmailStr
    password:str=Field(min_length=8,max_length=256)
class Question(BaseModel):
    question:str=Field(min_length=3,max_length=300)

def get_db():
    db=Session()
    try: yield db
    finally: db.close()

def seed():
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text("ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE SELECT ON TABLES FROM querypilot_reader"))
        conn.execute(text("REVOKE ALL ON users, query_audit FROM querypilot_reader"))
        conn.execute(text("GRANT SELECT ON customers, products, orders, order_items TO querypilot_reader"))
    rng=random.Random(20261228)
    with Session() as db:
        if db.query(Product).count()==0:
            products=[Product(name=n,category=c,price=Decimal(p)) for n,c,p in [
                ("Analytics Suite","Software","199"),("Edge Sensor","Hardware","79"),
                ("Network Gateway","Networking","249"),("Cloud Storage","Cloud","39"),
                ("Security Monitor","Software","129"),("Smart Camera","Hardware","159"),
                ("Data Connector","Software","89"),("Wireless Access Point","Networking","119"),
                ("Compute Node","Hardware","599"),("Backup Service","Cloud","29")]]
            db.add_all(products); db.flush()
            customers=[Customer(name=f"Customer {i:03}",region=["North","South","East","West","Central"][i%5],segment=["SMB","Enterprise","Consumer"][i%3]) for i in range(80)]
            db.add_all(customers); db.flush()
            now=datetime(2026,1,1,tzinfo=timezone.utc)
            for _ in range(800):
                order=Order(customer_id=rng.choice(customers).id,order_date=now-timedelta(days=rng.randrange(365)),status=rng.choices(["completed","pending","cancelled"],[82,12,6])[0])
                db.add(order); db.flush()
                for product in rng.sample(products,k=rng.randint(1,4)):
                    db.add(Item(order_id=order.id,product_id=product.id,quantity=rng.randint(1,5),unit_price=product.price))
        email=os.getenv("BOOTSTRAP_ADMIN_EMAIL","").lower()
        password=os.getenv("BOOTSTRAP_ADMIN_PASSWORD","")
        if len(password)<12 or password.startswith("replace-with"):
            raise RuntimeError("Set a unique administrator password of at least 12 characters")
        if email and password and db.query(User).filter_by(email=email).first() is None:
            db.add(User(email=email,password_hash=hasher.hash(password),role="admin",active=True))
        db.commit()

if "--seed" in sys.argv:
    seed()

app=FastAPI(title="QueryPilot Enterprise API",version="2.0.0")
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in os.getenv("CORS_ORIGINS","http://localhost:8080").split(",")],allow_credentials=True,allow_methods=["GET","POST"],allow_headers=["Authorization","Content-Type"])

def current_user(token:str=Depends(oauth),db=Depends(get_db)):
    try:
        payload=jwt.decode(token,SECRET,algorithms=["HS256"])
        uid=int(payload["sub"])
    except (JWTError,ValueError,KeyError):
        raise HTTPException(401,"Invalid or expired token")
    user=db.get(User,uid)
    if not user or not user.active:
        raise HTTPException(401,"Inactive account")
    return user

def require(*roles):
    def guard(user=Depends(current_user)):
        if user.role not in roles:
            raise HTTPException(403,"Insufficient role")
        return user
    return guard

@app.get("/api/v1/health/live")
def live():
    return {"status":"alive"}

@app.get("/api/v1/health/ready")
def ready():
    try:
        with reader.connect() as c: c.execute(text("SELECT 1"))
        return {"status":"ready"}
    except Exception:
        raise HTTPException(503,"Database unavailable")

@app.post("/api/v1/auth/login")
def login(payload:Login,db=Depends(get_db)):
    user=db.query(User).filter_by(email=payload.email.lower()).first()
    if not user or not user.active:
        raise HTTPException(401,"Email or password is incorrect")
    try: valid=hasher.verify(user.password_hash,payload.password)
    except (VerifyMismatchError,VerificationError): valid=False
    if not valid:
        raise HTTPException(401,"Email or password is incorrect")
    now=datetime.now(timezone.utc)
    token=jwt.encode({"sub":str(user.id),"role":user.role,"exp":now+timedelta(minutes=30),"iat":now},SECRET,algorithm="HS256")
    return {"access_token":token,"token_type":"bearer","expires_in":1800}

@app.get("/api/v1/auth/me")
def me(user=Depends(current_user)):
    return {"id":user.id,"email":user.email,"role":user.role}

CATALOG={
"total_revenue":("Total revenue","SELECT COALESCE(SUM(i.quantity*i.unit_price),0) AS total_revenue FROM orders o JOIN order_items i ON i.order_id=o.id WHERE o.status='completed'"),
"monthly_revenue":("Monthly revenue","SELECT TO_CHAR(DATE_TRUNC('month',o.order_date),'YYYY-MM') AS month,SUM(i.quantity*i.unit_price) AS revenue FROM orders o JOIN order_items i ON i.order_id=o.id WHERE o.status='completed' GROUP BY 1 ORDER BY 1"),
"revenue_by_region":("Revenue by region","SELECT c.region,SUM(i.quantity*i.unit_price) AS revenue,COUNT(DISTINCT o.id) AS orders FROM orders o JOIN customers c ON c.id=o.customer_id JOIN order_items i ON i.order_id=o.id WHERE o.status='completed' GROUP BY c.region ORDER BY revenue DESC"),
"top_products":("Top products","SELECT p.name AS product,SUM(i.quantity) AS units_sold,SUM(i.quantity*i.unit_price) AS revenue FROM order_items i JOIN products p ON p.id=i.product_id JOIN orders o ON o.id=i.order_id WHERE o.status='completed' GROUP BY p.id,p.name ORDER BY revenue DESC LIMIT 10"),
"customer_segments":("Revenue by customer segment","SELECT c.segment,COUNT(DISTINCT c.id) AS customers,SUM(i.quantity*i.unit_price) AS revenue FROM customers c JOIN orders o ON o.customer_id=c.id JOIN order_items i ON i.order_id=o.id WHERE o.status='completed' GROUP BY c.segment ORDER BY revenue DESC")}
def plan(q):
    q=" ".join(q.lower().split())
    if any(x in q for x in ["monthly","by month","month-wise","trend"]): key="monthly_revenue"
    elif "region" in q: key="revenue_by_region"
    elif any(x in q for x in ["top product","best-selling","products"]): key="top_products"
    elif any(x in q for x in ["segment","customer group"]): key="customer_segments"
    elif any(x in q for x in ["revenue","sales"]): key="total_revenue"
    else: raise ValueError("Unsupported. Try monthly revenue, revenue by region, top products, customer segments, or total revenue.")
    return key,CATALOG[key]

@app.get("/api/v1/overview")
def overview(user=Depends(current_user)):
    sql="SELECT COALESCE(SUM(i.quantity*i.unit_price),0) revenue,COUNT(DISTINCT o.id) orders,COUNT(DISTINCT o.customer_id) customers FROM orders o JOIN order_items i ON i.order_id=o.id WHERE o.status='completed'"
    with reader.connect() as c: r=c.execute(text(sql)).mappings().one()
    return {"total_revenue":float(r["revenue"]),"order_count":r["orders"],"customer_count":r["customers"]}

@app.post("/api/v1/query")
def query(payload:Question,db=Depends(get_db),user=Depends(require("admin","analyst"))):
    try: key,(title,sql)=plan(payload.question)
    except ValueError as e: raise HTTPException(422,str(e))
    start=perf_counter()
    with reader.connect() as c:
        result=c.execute(text(sql))
        rows=[{k:(float(v) if isinstance(v,Decimal) else v.isoformat() if isinstance(v,datetime) else v) for k,v in row.items()} for row in result.mappings()]
    elapsed=(perf_counter()-start)*1000
    db.add(Audit(user_id=user.id,question=payload.question,query_key=key,duration_ms=round(elapsed,3)))
    db.commit()
    return {"query_key":key,"title":title,"sql":sql,"columns":list(rows[0]) if rows else [],"rows":rows,"row_count":len(rows),"duration_ms":round(elapsed,3)}
