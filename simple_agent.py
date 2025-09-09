"""
Simplified AI agent that handles food ordering without external dependencies
"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from database import get_db, FoodItem, FoodCategory, Cart, CartItem, Order, OrderItem, DayOfWeek, OrderStatus
from simple_ai import simple_ai

class SimpleFoodAgent:
    def __init__(self):
        self.ai = simple_ai
        self.user_sessions = {}  # In-memory session storage

    def get_session_state(self, session_id: str) -> Dict:
        """Get or create session state"""
        if session_id not in self.user_sessions:
            self.user_sessions[session_id] = {
                'current_cart': [],
                'selected_day': None,
                'last_search': None
            }
        return self.user_sessions[session_id]

    async def process_message(self, user_message: str, user_id: int, session_id: str) -> str:
        """Process user message and return AI response"""
        
        # Get session state
        session_state = self.get_session_state(session_id)
        
        # Classify intent
        intent = self.ai.classify_intent(user_message)
        
        # Route to appropriate handler
        if intent == "SEARCH_FOOD":
            return await self.handle_food_search(user_message, session_state, user_id)
        elif intent == "CART":
            return await self.handle_cart_action(user_message, session_state, user_id)
        elif intent == "SELECT_DAY":
            return await self.handle_day_selection(user_message, session_state)
        elif intent == "ORDER":
            return await self.handle_order_placement(session_state, user_id)
        elif intent == "HELP":
            return self.ai.generate_help_response()
        else:
            # Default greeting or help
            if not user_message or len(user_message.strip()) < 3:
                return self.ai.generate_greeting()
            return self.ai.generate_help_response()

    async def handle_food_search(self, message: str, session_state: Dict, user_id: int) -> str:
        """Handle food search queries"""
        search_query = self.ai.extract_food_search(message)
        session_state['last_search'] = search_query
        
        # Search database
        db = next(get_db())
        try:
            # Get all available food items
            food_items = db.query(FoodItem).filter(FoodItem.is_available == True).all()
            
            # Simple text matching
            matching_items = []
            search_terms = search_query.lower().split()
            
            for item in food_items:
                item_text = f"{item.name} {item.description} {item.category.name}".lower()
                if any(term in item_text for term in search_terms):
                    matching_items.append({
                        'id': item.id,
                        'name': item.name,
                        'description': item.description,
                        'price': item.price,
                        'category': item.category.name
                    })
            
            return self.ai.generate_search_response(search_query, matching_items)
            
        finally:
            db.close()

    async def handle_cart_action(self, message: str, session_state: Dict, user_id: int) -> str:
        """Handle cart-related actions"""
        action_data = self.ai.parse_cart_action(message)
        action = action_data["action"]
        item_name = action_data["item_name"]
        quantity = action_data.get("quantity", 1)
        
        db = next(get_db())
        try:
            if action == "add" and item_name:
                # Find the food item
                food_item = db.query(FoodItem).filter(
                    FoodItem.name.ilike(f"%{item_name}%"),
                    FoodItem.is_available == True
                ).first()
                
                if food_item:
                    # Add to session cart
                    session_state['current_cart'].append({
                        'id': food_item.id,
                        'name': food_item.name,
                        'price': food_item.price,
                        'quantity': quantity
                    })
                    return self.ai.generate_cart_response("add", food_item.name, session_state['current_cart'], True)
                else:
                    return self.ai.generate_cart_response("add", item_name, None, False)
            
            elif action == "view":
                return self.ai.generate_cart_response("view", None, session_state['current_cart'])
            
            else:
                return self.ai.generate_cart_response("unknown")
                
        finally:
            db.close()

    async def handle_day_selection(self, message: str, session_state: Dict) -> str:
        """Handle day selection for delivery"""
        selected_day = self.ai.extract_day(message)
        session_state['selected_day'] = selected_day
        
        return self.ai.generate_day_response(selected_day)

    async def handle_order_placement(self, session_state: Dict, user_id: int) -> str:
        """Handle order placement"""
        current_cart = session_state.get('current_cart', [])
        selected_day = session_state.get('selected_day')
        
        if not current_cart:
            return "Your cart is empty! Please add some items before placing an order."
        
        if not selected_day:
            return "Please select which day you'd like your order delivered."
        
        db = next(get_db())
        try:
            # Calculate total
            total_amount = sum(item['price'] * item['quantity'] for item in current_cart)
            order_number = f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            
            # Map day to enum
            day_mapping = {
                'monday': DayOfWeek.MONDAY,
                'tuesday': DayOfWeek.TUESDAY,
                'wednesday': DayOfWeek.WEDNESDAY,
                'thursday': DayOfWeek.THURSDAY,
                'friday': DayOfWeek.FRIDAY,
                'saturday': DayOfWeek.SATURDAY,
                'sunday': DayOfWeek.SUNDAY,
                'today': DayOfWeek.MONDAY,
                'tomorrow': DayOfWeek.TUESDAY
            }
            
            day_enum = day_mapping.get(selected_day, DayOfWeek.MONDAY)
            delivery_date = datetime.now() + timedelta(days=1)
            
            # Create order
            order = Order(
                user_id=user_id,
                order_number=order_number,
                day_of_week=day_enum,
                delivery_date=delivery_date,
                status=OrderStatus.PENDING,
                total_amount=total_amount,
                delivery_address="Default address"
            )
            
            db.add(order)
            db.flush()
            
            # Add order items
            for cart_item in current_cart:
                order_item = OrderItem(
                    order_id=order.id,
                    food_item_id=cart_item['id'],
                    quantity=cart_item['quantity'],
                    unit_price=cart_item['price']
                )
                db.add(order_item)
            
            db.commit()
            
            # Clear cart
            session_state['current_cart'] = []
            
            return self.ai.generate_order_response(
                True, order_number, total_amount, selected_day
            )
            
        except Exception as e:
            print(f"Order placement error: {e}")
            return self.ai.generate_order_response(False)
        finally:
            db.close()

# Global instance
simple_food_agent = SimpleFoodAgent()