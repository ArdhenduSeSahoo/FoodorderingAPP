import os
import asyncio
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List, Optional

from database import get_db, User, FoodItem, FoodCategory, Cart, CartItem, Order, DayOfWeek, OrderStatus
from auth import get_password_hash, create_access_token, get_current_user, create_user_session
from simple_agent import simple_food_agent

app = FastAPI(
    title="AI Food Ordering Chatbot",
    description="Multi-user AI agentic food ordering system with LangGraph and Ollama",
    version="1.0.0"
)

# CORS middleware for multi-device sync
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer()

# Pydantic models for API
class UserCreate(BaseModel):
    username: str
    email: str
    password: str
    full_name: Optional[str] = None

class UserLogin(BaseModel):
    username: str
    password: str

class ChatMessage(BaseModel):
    message: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    session_id: str

# Initialize database with sample data
@app.on_event("startup")
async def startup_event():
    db = next(get_db())
    
    # Create sample food categories if they don't exist
    if not db.query(FoodCategory).first():
        categories = [
            FoodCategory(name="Pizza", description="Delicious pizzas with various toppings"),
            FoodCategory(name="Burgers", description="Juicy burgers and sandwiches"),
            FoodCategory(name="Asian", description="Asian cuisine including Chinese, Thai, and Japanese"),
            FoodCategory(name="Italian", description="Authentic Italian dishes"),
            FoodCategory(name="Desserts", description="Sweet treats and desserts"),
            FoodCategory(name="Beverages", description="Refreshing drinks and beverages")
        ]
        
        for category in categories:
            db.add(category)
        
        db.commit()
        
        # Create sample food items
        sample_foods = [
            # Pizza
            FoodItem(name="Margherita Pizza", description="Classic pizza with tomato sauce, mozzarella, and basil", price=12.99, category_id=1, ingredients='["tomato sauce", "mozzarella", "basil", "olive oil"]', tags='["vegetarian", "classic"]'),
            FoodItem(name="Pepperoni Pizza", description="Traditional pepperoni pizza with mozzarella cheese", price=14.99, category_id=1, ingredients='["tomato sauce", "mozzarella", "pepperoni"]', tags='["classic", "meat"]'),
            FoodItem(name="Supreme Pizza", description="Loaded pizza with pepperoni, sausage, peppers, and onions", price=17.99, category_id=1, ingredients='["tomato sauce", "mozzarella", "pepperoni", "sausage", "bell peppers", "onions"]', tags='["meat", "loaded"]'),
            
            # Burgers
            FoodItem(name="Classic Cheeseburger", description="Juicy beef patty with cheese, lettuce, tomato, and pickles", price=10.99, category_id=2, ingredients='["beef patty", "cheese", "lettuce", "tomato", "pickles", "bun"]', tags='["beef", "classic"]'),
            FoodItem(name="BBQ Bacon Burger", description="Beef burger with BBQ sauce, bacon, and onion rings", price=13.99, category_id=2, ingredients='["beef patty", "BBQ sauce", "bacon", "onion rings", "bun"]', tags='["beef", "bacon", "bbq"]'),
            FoodItem(name="Veggie Burger", description="Plant-based patty with avocado and fresh vegetables", price=11.99, category_id=2, ingredients='["veggie patty", "avocado", "lettuce", "tomato", "cucumber", "bun"]', tags='["vegetarian", "healthy"]'),
            
            # Asian
            FoodItem(name="Chicken Pad Thai", description="Stir-fried rice noodles with chicken, bean sprouts, and peanuts", price=13.99, category_id=3, ingredients='["rice noodles", "chicken", "bean sprouts", "peanuts", "lime", "pad thai sauce"]', tags='["thai", "chicken", "noodles"]'),
            FoodItem(name="Beef Lo Mein", description="Soft noodles with beef and mixed vegetables in savory sauce", price=14.99, category_id=3, ingredients='["lo mein noodles", "beef", "mixed vegetables", "soy sauce"]', tags='["chinese", "beef", "noodles"]'),
            FoodItem(name="Vegetable Fried Rice", description="Wok-fried rice with mixed vegetables and soy sauce", price=9.99, category_id=3, ingredients='["rice", "mixed vegetables", "soy sauce", "garlic", "ginger"]', tags='["chinese", "vegetarian", "rice"]'),
            
            # Italian
            FoodItem(name="Chicken Alfredo", description="Creamy fettuccine pasta with grilled chicken", price=15.99, category_id=4, ingredients='["fettuccine pasta", "chicken breast", "alfredo sauce", "parmesan cheese"]', tags='["pasta", "chicken", "creamy"]'),
            FoodItem(name="Spaghetti Bolognese", description="Traditional meat sauce over spaghetti pasta", price=14.99, category_id=4, ingredients='["spaghetti", "ground beef", "tomato sauce", "herbs", "parmesan"]', tags='["pasta", "beef", "tomato"]'),
            FoodItem(name="Margherita Pasta", description="Fresh tomato and basil pasta with mozzarella", price=12.99, category_id=4, ingredients='["penne pasta", "fresh tomatoes", "basil", "mozzarella", "olive oil"]', tags='["pasta", "vegetarian", "fresh"]'),
            
            # Desserts
            FoodItem(name="Chocolate Brownie", description="Rich chocolate brownie with vanilla ice cream", price=6.99, category_id=5, ingredients='["chocolate", "flour", "butter", "sugar", "vanilla ice cream"]', tags='["chocolate", "dessert", "sweet"]'),
            FoodItem(name="Cheesecake", description="New York style cheesecake with berry topping", price=7.99, category_id=5, ingredients='["cream cheese", "graham cracker crust", "mixed berries"]', tags='["cheesecake", "dessert", "berries"]'),
            
            # Beverages
            FoodItem(name="Fresh Orange Juice", description="Freshly squeezed orange juice", price=3.99, category_id=6, ingredients='["fresh oranges"]', tags='["fresh", "healthy", "vitamin c"]'),
            FoodItem(name="Iced Coffee", description="Cold brew coffee served over ice", price=4.99, category_id=6, ingredients='["cold brew coffee", "ice"]', tags='["coffee", "cold", "caffeine"]')
        ]
        
        for food in sample_foods:
            db.add(food)
        
        db.commit()
    
    db.close()

# Authentication endpoints
@app.post("/api/register")
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    # Check if user already exists
    existing_user = db.query(User).filter(
        (User.username == user_data.username) | (User.email == user_data.email)
    ).first()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already registered"
        )
    
    # Create new user
    hashed_password = get_password_hash(user_data.password)
    new_user = User(
        username=user_data.username,
        email=user_data.email,
        hashed_password=hashed_password,
        full_name=user_data.full_name
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    # Create access token
    access_token = create_access_token(data={"sub": new_user.username})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": new_user.id,
        "username": new_user.username
    }

@app.post("/api/login")
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    from auth import verify_password
    
    user = db.query(User).filter(User.username == user_data.username).first()
    
    if not user or not verify_password(user_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    
    access_token = create_access_token(data={"sub": user.username})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "username": user.username
    }

# Chat endpoint - Main AI interaction
@app.post("/api/chat", response_model=ChatResponse)
async def chat_with_ai(
    chat_data: ChatMessage,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Create or use existing session
    session_id = chat_data.session_id
    if not session_id:
        session_id = create_user_session(db, int(current_user.id))
    
    try:
        # Process message through AI agent
        response = await simple_food_agent.process_message(
            user_message=chat_data.message,
            user_id=int(current_user.id),
            session_id=session_id
        )
        
        return ChatResponse(response=response, session_id=session_id)
        
    except Exception as e:
        print(f"Chat error: {e}")
        return ChatResponse(
            response="I'm sorry, I encountered an error. Please try again.",
            session_id=session_id
        )

# Food items endpoint
@app.get("/api/food-items")
async def get_food_items(
    category_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(FoodItem).filter(FoodItem.is_available == True)
    
    if category_id:
        query = query.filter(FoodItem.category_id == category_id)
    
    food_items = query.all()
    
    return [
        {
            "id": item.id,
            "name": item.name,
            "description": item.description,
            "price": item.price,
            "category": item.category.name,
            "preparation_time": item.preparation_time
        }
        for item in food_items
    ]

# Categories endpoint
@app.get("/api/categories")
async def get_categories(db: Session = Depends(get_db)):
    categories = db.query(FoodCategory).all()
    return [
        {
            "id": cat.id,
            "name": cat.name,
            "description": cat.description
        }
        for cat in categories
    ]

# Orders endpoint
@app.get("/api/orders")
async def get_user_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    orders = db.query(Order).filter(Order.user_id == current_user.id).order_by(Order.created_at.desc()).all()
    
    return [
        {
            "id": order.id,
            "order_number": order.order_number,
            "day_of_week": order.day_of_week.value,
            "delivery_date": order.delivery_date.isoformat(),
            "status": order.status.value,
            "total_amount": order.total_amount,
            "created_at": order.created_at.isoformat(),
            "items": [
                {
                    "name": item.food_item.name,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price
                }
                for item in order.order_items
            ]
        }
        for order in orders
    ]

# Serve the HTML client
@app.get("/client")
async def serve_client():
    from fastapi.responses import FileResponse
    return FileResponse("client.html")

# Health check
@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.utcnow()}

@app.get("/")
async def root():
    return {"message": "AI Food Ordering Chatbot API is running! Visit /client for the web interface."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=5000,
        reload=True,
        log_level="info"
    )