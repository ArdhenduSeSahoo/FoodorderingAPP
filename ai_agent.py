import json
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db, FoodItem, FoodCategory, Cart, CartItem, Order, OrderItem, DayOfWeek, OrderStatus
import httpx

class ConversationState(BaseModel):
    messages: List[Dict[str, Any]] = []
    current_step: str = "greeting"
    user_id: int
    session_id: str
    selected_day: Optional[str] = None
    current_cart: List[Dict[str, Any]] = []
    search_query: Optional[str] = None
    recommended_items: List[Dict[str, Any]] = []

class FoodOrderingAgent:
    def __init__(self, ollama_url: str = "http://localhost:11434"):
        self.ollama_url = ollama_url
        self.checkpointer = MemorySaver()
        self.graph = self._build_graph()
        
    def _build_graph(self):
        # Define the workflow graph
        workflow = StateGraph(ConversationState)
        
        # Add nodes
        workflow.add_node("greeting", self.greeting_node)
        workflow.add_node("understand_intent", self.understand_intent_node)
        workflow.add_node("search_food", self.search_food_node)
        workflow.add_node("recommend_items", self.recommend_items_node)
        workflow.add_node("manage_cart", self.manage_cart_node)
        workflow.add_node("select_day", self.select_day_node)
        workflow.add_node("place_order", self.place_order_node)
        workflow.add_node("provide_help", self.provide_help_node)
        
        # Set entry point
        workflow.set_entry_point("greeting")
        
        # Define conditional edges
        workflow.add_conditional_edges(
            "greeting",
            self.route_after_greeting,
            {
                "understand_intent": "understand_intent",
                "provide_help": "provide_help"
            }
        )
        
        workflow.add_conditional_edges(
            "understand_intent",
            self.route_after_intent,
            {
                "search_food": "search_food",
                "manage_cart": "manage_cart",
                "select_day": "select_day",
                "place_order": "place_order",
                "provide_help": "provide_help"
            }
        )
        
        workflow.add_conditional_edges(
            "search_food",
            self.route_after_search,
            {
                "recommend_items": "recommend_items",
                "understand_intent": "understand_intent"
            }
        )
        
        workflow.add_edge("recommend_items", "understand_intent")
        workflow.add_edge("manage_cart", "understand_intent")
        workflow.add_edge("select_day", "understand_intent")
        workflow.add_edge("place_order", END)
        workflow.add_edge("provide_help", "understand_intent")
        
        return workflow.compile(checkpointer=self.checkpointer)
    
    async def _call_ollama(self, messages: List[Dict], model: str = "llama3.2"):
        """Call Ollama API for LLM responses"""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.ollama_url}/api/chat",
                    json={
                        "model": model,
                        "messages": messages,
                        "stream": False
                    }
                )
                if response.status_code == 200:
                    return response.json()["message"]["content"]
                else:
                    return "I'm having trouble connecting to my language model. Please try again."
        except Exception as e:
            print(f"Ollama API error: {e}")
            return "I'm having trouble processing your request right now. Please try again."
    
    async def greeting_node(self, state: ConversationState) -> Dict:
        if not state.messages:
            greeting = "Hello! I'm your AI food ordering assistant. I can help you find delicious food for any day of the week, add items to your cart, and place orders. What can I help you with today?"
            state.messages.append({"role": "assistant", "content": greeting})
        
        return {"messages": state.messages, "current_step": "understand_intent"}
    
    async def understand_intent_node(self, state: ConversationState) -> Dict:
        if not state.messages:
            return state.dict()
            
        last_message = state.messages[-1]
        if last_message["role"] != "user":
            return state.dict()
        
        user_message = last_message["content"]
        
        # Create intent classification prompt
        messages = [
            {"role": "system", "content": """You are an intent classifier for a food ordering system. Classify the user's intent from these categories:
            
            1. SEARCH_FOOD - User wants to find food items (e.g., "I want pizza", "show me desserts", "what Indian food do you have?")
            2. MANAGE_CART - User wants to add/remove items from cart (e.g., "add to cart", "remove item", "show my cart")
            3. SELECT_DAY - User wants to specify a day for ordering (e.g., "for Monday", "next Tuesday", "this weekend")
            4. PLACE_ORDER - User wants to place an order (e.g., "place order", "checkout", "confirm order")
            5. HELP - User needs help or has questions (e.g., "help", "how does this work?", "what can you do?")
            
            Respond with only the category name (e.g., "SEARCH_FOOD")."""},
            {"role": "user", "content": user_message}
        ]
        
        intent = await self._call_ollama(messages)
        state.current_step = intent.strip()
        
        return {"current_step": state.current_step, "messages": state.messages}
    
    async def search_food_node(self, state: ConversationState) -> Dict:
        last_message = state.messages[-1]["content"]
        
        # Extract search query using LLM
        messages = [
            {"role": "system", "content": "Extract the food search query from the user's message. Return only the food type or cuisine they're looking for (e.g., 'pizza', 'Indian food', 'desserts', 'healthy options')."},
            {"role": "user", "content": last_message}
        ]
        
        search_query = await self._call_ollama(messages)
        state.search_query = search_query.strip()
        
        # Search database for matching food items
        db = next(get_db())
        food_items = db.query(FoodItem).filter(
            FoodItem.is_available == True
        ).all()
        
        # Simple text matching for demo (can be enhanced with vector search)
        matching_items = []
        search_terms = state.search_query.lower().split()
        
        for item in food_items:
            item_text = f"{item.name} {item.description} {item.category.name}".lower()
            if any(term in item_text for term in search_terms):
                matching_items.append({
                    "id": item.id,
                    "name": item.name,
                    "description": item.description,
                    "price": item.price,
                    "category": item.category.name
                })
        
        if matching_items:
            state.recommended_items = matching_items[:5]  # Top 5 matches
            response = f"I found these great options for '{state.search_query}':\n\n"
            for i, item in enumerate(state.recommended_items, 1):
                response += f"{i}. {item['name']} - ${item['price']:.2f}\n   {item['description']}\n\n"
            response += "Would you like to add any of these to your cart? Just tell me the name or number!"
        else:
            response = f"I couldn't find any items matching '{state.search_query}'. Would you like me to show you our full menu or search for something else?"
        
        state.messages.append({"role": "assistant", "content": response})
        db.close()
        
        return {"messages": state.messages, "search_query": state.search_query, "recommended_items": state.recommended_items}
    
    async def recommend_items_node(self, state: ConversationState) -> Dict:
        # This node handles the recommendation display logic
        return state.dict()
    
    async def manage_cart_node(self, state: ConversationState) -> Dict:
        last_message = state.messages[-1]["content"]
        
        # Parse cart action using LLM
        messages = [
            {"role": "system", "content": """Parse the user's cart action. Return a JSON with:
            {
                "action": "add" or "remove" or "view",
                "item_name": "name of food item" or null,
                "quantity": number or 1
            }"""},
            {"role": "user", "content": last_message}
        ]
        
        cart_action = await self._call_ollama(messages)
        
        try:
            action_data = json.loads(cart_action)
            action = action_data.get("action", "view")
            item_name = action_data.get("item_name")
            quantity = action_data.get("quantity", 1)
            
            db = next(get_db())
            
            if action == "add" and item_name:
                # Find the food item
                food_item = db.query(FoodItem).filter(
                    FoodItem.name.ilike(f"%{item_name}%"),
                    FoodItem.is_available == True
                ).first()
                
                if food_item:
                    # Add to current cart state
                    state.current_cart.append({
                        "id": food_item.id,
                        "name": food_item.name,
                        "price": food_item.price,
                        "quantity": quantity
                    })
                    response = f"Added {quantity} x {food_item.name} to your cart! Total so far: ${sum(item['price'] * item['quantity'] for item in state.current_cart):.2f}"
                else:
                    response = f"I couldn't find '{item_name}' in our menu. Please try a different name or search again."
            
            elif action == "view":
                if state.current_cart:
                    response = "Your current cart:\n\n"
                    total = 0
                    for item in state.current_cart:
                        item_total = item['price'] * item['quantity']
                        response += f"• {item['quantity']} x {item['name']} - ${item_total:.2f}\n"
                        total += item_total
                    response += f"\nTotal: ${total:.2f}\n\nWhich day would you like this delivered?"
                else:
                    response = "Your cart is empty. Search for some delicious food to add!"
            
            else:
                response = "I'm not sure what you'd like to do with your cart. You can say 'add [item name]', 'remove [item name]', or 'show my cart'."
            
            db.close()
            
        except Exception as e:
            response = "I had trouble understanding your cart request. Please try again with commands like 'add pizza' or 'show my cart'."
        
        state.messages.append({"role": "assistant", "content": response})
        
        return {"messages": state.messages, "current_cart": state.current_cart}
    
    async def select_day_node(self, state: ConversationState) -> Dict:
        last_message = state.messages[-1]["content"]
        
        # Parse day selection using LLM
        messages = [
            {"role": "system", "content": """Extract the day of the week from the user's message. 
            Return only the day name in lowercase (monday, tuesday, wednesday, thursday, friday, saturday, sunday).
            If no specific day is mentioned, return 'today'."""},
            {"role": "user", "content": last_message}
        ]
        
        selected_day = await self._call_ollama(messages)
        state.selected_day = selected_day.strip().lower()
        
        response = f"Great! I'll set your delivery for {state.selected_day}. "
        if state.current_cart:
            response += "Your cart is ready to order. Would you like to place this order?"
        else:
            response += "What would you like to order for that day?"
        
        state.messages.append({"role": "assistant", "content": response})
        
        return {"messages": state.messages, "selected_day": state.selected_day}
    
    async def place_order_node(self, state: ConversationState) -> Dict:
        if not state.current_cart:
            response = "Your cart is empty! Please add some items before placing an order."
            state.messages.append({"role": "assistant", "content": response})
            return {"messages": state.messages}
        
        if not state.selected_day:
            response = "Please select which day you'd like your order delivered."
            state.messages.append({"role": "assistant", "content": response})
            return {"messages": state.messages}
        
        try:
            db = next(get_db())
            
            # Create order
            total_amount = sum(item['price'] * item['quantity'] for item in state.current_cart)
            order_number = f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            
            # Map day string to enum
            day_mapping = {
                'monday': DayOfWeek.MONDAY,
                'tuesday': DayOfWeek.TUESDAY,
                'wednesday': DayOfWeek.WEDNESDAY,
                'thursday': DayOfWeek.THURSDAY,
                'friday': DayOfWeek.FRIDAY,
                'saturday': DayOfWeek.SATURDAY,
                'sunday': DayOfWeek.SUNDAY,
                'today': DayOfWeek.MONDAY  # Default fallback
            }
            
            day_enum = day_mapping.get(state.selected_day, DayOfWeek.MONDAY)
            
            # Calculate delivery date (simplified logic)
            delivery_date = datetime.now() + timedelta(days=1)
            
            order = Order(
                user_id=state.user_id,
                order_number=order_number,
                day_of_week=day_enum,
                delivery_date=delivery_date,
                status=OrderStatus.PENDING,
                total_amount=total_amount,
                delivery_address="Default address"  # In production, get from user
            )
            
            db.add(order)
            db.flush()  # Get the order ID
            
            # Add order items
            for cart_item in state.current_cart:
                order_item = OrderItem(
                    order_id=order.id,
                    food_item_id=cart_item['id'],
                    quantity=cart_item['quantity'],
                    unit_price=cart_item['price']
                )
                db.add(order_item)
            
            db.commit()
            
            response = f"""🎉 Order placed successfully!
            
Order Number: {order_number}
Delivery Day: {state.selected_day.title()}
Total: ${total_amount:.2f}
Status: Confirmed

Your delicious food will be prepared and delivered. You can track your order status anytime!

Is there anything else I can help you with today?"""
            
            # Clear cart after successful order
            state.current_cart = []
            
            db.close()
            
        except Exception as e:
            response = f"I encountered an error while placing your order. Please try again. Error: {str(e)}"
        
        state.messages.append({"role": "assistant", "content": response})
        
        return {"messages": state.messages, "current_cart": state.current_cart}
    
    async def provide_help_node(self, state: ConversationState) -> Dict:
        help_message = """I'm your AI food ordering assistant! Here's what I can help you with:

🔍 **Search for Food**: Say "I want pizza" or "show me Italian food"
🛒 **Manage Cart**: Say "add to cart", "show my cart", or "remove item"
📅 **Select Day**: Tell me which day you want delivery like "for Monday" or "next Friday"  
📦 **Place Orders**: When ready, say "place order" or "checkout"

I can help you find food for any day of the week and manage multiple orders. Just tell me what you're craving!

What would you like to do?"""
        
        state.messages.append({"role": "assistant", "content": help_message})
        
        return {"messages": state.messages}
    
    # Routing functions
    def route_after_greeting(self, state: ConversationState) -> str:
        if len(state.messages) <= 1:
            return "understand_intent"
        return "provide_help"
    
    def route_after_intent(self, state: ConversationState) -> str:
        step = state.current_step.upper()
        routing_map = {
            "SEARCH_FOOD": "search_food",
            "MANAGE_CART": "manage_cart", 
            "SELECT_DAY": "select_day",
            "PLACE_ORDER": "place_order",
            "HELP": "provide_help"
        }
        return routing_map.get(step, "provide_help")
    
    def route_after_search(self, state: ConversationState) -> str:
        if state.recommended_items:
            return "recommend_items"
        return "understand_intent"
    
    async def process_message(self, user_message: str, user_id: int, session_id: str) -> str:
        """Main entry point for processing user messages"""
        
        # Initialize conversation state
        state = ConversationState(user_id=user_id, session_id=session_id)
        
        # Add user message
        state.messages.append({"role": "user", "content": user_message})
        
        # Process through graph (simplified for demo)
        current_state = state.dict()
        
        # Run greeting if no messages yet
        if len(state.messages) == 1:
            result = await self.greeting_node(state)
            current_state.update(result)
            state = ConversationState(**current_state)
        
        # Process intent and respond
        result = await self.understand_intent_node(state)
        current_state.update(result)
        state = ConversationState(**current_state)
        
        # Route based on intent
        intent = state.current_step.upper()
        if intent == "SEARCH_FOOD":
            result = await self.search_food_node(state)
            current_state.update(result)
        elif intent == "MANAGE_CART":
            result = await self.manage_cart_node(state)
            current_state.update(result)
        elif intent == "SELECT_DAY":
            result = await self.select_day_node(state)
            current_state.update(result)
        elif intent == "PLACE_ORDER":
            result = await self.place_order_node(state)
            current_state.update(result)
        else:
            result = await self.provide_help_node(state)
            current_state.update(result)
        
        # Update state and get final result
        final_state = ConversationState(**current_state)
        
        # Return the last assistant message
        assistant_messages = [msg for msg in final_state.messages if msg["role"] == "assistant"]
        if assistant_messages:
            return assistant_messages[-1]["content"]
        else:
            return "I'm sorry, I didn't understand. Can you please try again?"

# Global agent instance
food_agent = FoodOrderingAgent()