from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text  # ✅ FIXED: Import `text` to avoid NameError
from pydantic import BaseModel, EmailStr
import bcrypt
import uvicorn
from contextlib import asynccontextmanager
from database_models import User, db_engine, SessionLocal, Base, Messages
from jwt_token import generate_jwt , verify_jwt  # Your JWT helper
from fastapi import Query
app = FastAPI()

from fastapi.middleware.cors import CORSMiddleware



@asynccontextmanager
async def lifespan(app: FastAPI):
    # ✅ This runs once when the app starts
    Base.metadata.create_all(bind=db_engine)
    yield
    # 🔒 You can also close DB connections or cleanup here if needed

app = FastAPI(lifespan=lifespan)


# ✅ Apply CORS to the correct instance
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",      # for local dev
        "http://localhost:8000",      # optional
        "http://10.10.11.173",   # Optional alternative
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ✅ Database Session Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()



# ✅ Login Schema
class LoginRequest(BaseModel):
    email: str
    password: str

@app.get("/")
def read_root():
    return {"message": "Backend is up and running"}





# ✅ /check_user route
@app.post("/check_user")
def check_user(request: LoginRequest, db: Session = Depends(get_db)):
    if not request.email or not request.password:
        raise HTTPException(status_code=400, detail="Email and password are required")

    user = db.query(User).filter_by(email=request.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="Email doesn't exist")

    if not bcrypt.checkpw(request.password.encode('utf-8'), user.password.encode('utf-8')):
        raise HTTPException(status_code=401, detail="Password incorrect")

    token = generate_jwt(user.id)
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "token": token
    }

# ✅ Register Schema
class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str

# ✅ /add_user route
@app.post("/add_user")
def add_user(request: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=request.email).first():
        raise HTTPException(status_code=409, detail="Email already exists")

    hashed_password = bcrypt.hashpw(request.password.encode('utf-8'), bcrypt.gensalt())
    new_user = User(
        name=request.name,
        email=request.email,
        password=hashed_password.decode('utf-8')
    )
    db.add(new_user)
    db.commit()


    return {"message": "User added successfully"}

@app.get("/search_users")
def search_users(search: str = Query(default="", description="Search by user name"), db: Session = Depends(get_db)):
    if search == "":
        return []

    users = db.query(User).filter(User.name.ilike(f"%{search}%")).all()
    return [{"id": user.id, "name": user.name} for user in users]



# ✅ SendMessage Schema
class SendMessageRequest(BaseModel):
    recipient_id: int
    message: str

# ✅ /send_message route
@app.post("/send_message")
def send_message(
    request: Request,
    body: SendMessageRequest,
    db: Session = Depends(get_db)
):
    # Extract and verify JWT
    auth_header = request.headers.get("Authorization")
    current_user_id = verify_jwt(auth_header)
    if current_user_id is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    if not body.recipient_id or not body.message:
        raise HTTPException(status_code=400, detail="Recipient and message required")

    user_message = Messages(
        sender_id=current_user_id,
        recipient_id=body.recipient_id,
        text=body.message
    )
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    return {"data": user_message.to_dict()}




# ✅ /get_messages_with_user
@app.get("/get_messages_with_user/{recipient_id}")
def get_messages_with_user(
    recipient_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    # Verify JWT
    auth_header = request.headers.get("Authorization")
    current_user_id = verify_jwt(auth_header)
    if current_user_id is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    # Fetch messages between current_user and recipient
    messages = db.query(Messages).filter(
        ((Messages.sender_id == current_user_id) & (Messages.recipient_id == recipient_id)) |
        ((Messages.sender_id == recipient_id) & (Messages.recipient_id == current_user_id))
    ).order_by(Messages.timestamp).all()

    return {"messages": [m.to_dict() for m in messages]}


# ✅ /get_active_chats
@app.get("/get_active_chats")
def get_active_chats(
    request: Request,
    db: Session = Depends(get_db)
):
    # Verify JWT
    auth_header = request.headers.get("Authorization")
    current_user_id = verify_jwt(auth_header)
    if current_user_id is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    # Return all users except current user
    users = db.query(User).filter(User.id != current_user_id).all()
    user_list = [{"id": user.id, "name": user.name} for user in users]

    return {"users": user_list}

# ✅ Run the app with Uvicorn
if __name__ == "__main__":
    import os
    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
















































































