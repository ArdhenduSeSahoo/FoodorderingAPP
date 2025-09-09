"""
Simple AI agent that provides intelligent food ordering assistance without external LLM dependencies.
Uses rule-based natural language processing for demonstration.
"""

import re
import json
import random
from typing import Dict, List, Optional
from datetime import datetime, timedelta

class SimpleFoodAI:
    def __init__(self):
        self.food_keywords = {
            'pizza': ['pizza', 'pizzas', 'margherita', 'pepperoni', 'supreme'],
            'burger': ['burger', 'burgers', 'cheeseburger', 'hamburger', 'beef'],
            'asian': ['asian', 'chinese', 'thai', 'pad thai', 'lo mein', 'fried rice', 'noodles'],
            'italian': ['italian', 'pasta', 'alfredo', 'bolognese', 'spaghetti', 'fettuccine'],
            'dessert': ['dessert', 'desserts', 'sweet', 'brownie', 'cheesecake', 'chocolate'],
            'drink': ['drink', 'drinks', 'beverage', 'juice', 'coffee', 'tea']
        }
        
        self.days = {
            'monday': ['monday', 'mon'],
            'tuesday': ['tuesday', 'tue', 'tues'],
            'wednesday': ['wednesday', 'wed'],
            'thursday': ['thursday', 'thu', 'thur'],
            'friday': ['friday', 'fri'],
            'saturday': ['saturday', 'sat'],
            'sunday': ['sunday', 'sun'],
            'today': ['today', 'now'],
            'tomorrow': ['tomorrow']
        }
        
        self.intent_patterns = {
            'search': [
                r'(want|need|looking for|find|show me|get me)',
                r'(what.*have|what.*available)',
                r'(menu|food|items)'
            ],
            'cart': [
                r'(add.*cart|add.*order)',
                r'(cart|my cart|show cart)',
                r'(remove|delete)'
            ],
            'order': [
                r'(place.*order|order|checkout)',
                r'(confirm|ready)'
            ],
            'help': [
                r'(help|how|what can)',
                r'(guide|assistance)'
            ]
        }

    def classify_intent(self, message: str) -> str:
        """Classify user intent based on message content"""
        message_lower = message.lower()
        
        # Check for each intent
        for intent, patterns in self.intent_patterns.items():
            for pattern in patterns:
                if re.search(pattern, message_lower):
                    return intent.upper()
        
        # Default to search if food keywords are mentioned
        for category, keywords in self.food_keywords.items():
            if any(keyword in message_lower for keyword in keywords):
                return "SEARCH_FOOD"
        
        # Check for day mentions
        for day, variations in self.days.items():
            if any(var in message_lower for var in variations):
                return "SELECT_DAY"
                
        return "HELP"

    def extract_food_search(self, message: str) -> str:
        """Extract food search query from message"""
        message_lower = message.lower()
        
        # Find matching food categories
        matches = []
        for category, keywords in self.food_keywords.items():
            if any(keyword in message_lower for keyword in keywords):
                matches.append(category)
        
        if matches:
            return matches[0]  # Return first match
        
        # Extract nouns that might be food items
        food_words = []
        words = message_lower.split()
        for word in words:
            if len(word) > 3 and word not in ['want', 'need', 'looking', 'show', 'find', 'what', 'have']:
                food_words.append(word)
        
        return ' '.join(food_words[:2]) if food_words else "food"

    def extract_day(self, message: str) -> str:
        """Extract day from message"""
        message_lower = message.lower()
        
        for day, variations in self.days.items():
            if any(var in message_lower for var in variations):
                return day
        
        return "today"

    def parse_cart_action(self, message: str) -> Dict:
        """Parse cart-related actions"""
        message_lower = message.lower()
        
        if any(word in message_lower for word in ['add', 'put', 'include']):
            # Extract item name (simplified)
            words = message.split()
            item_words = []
            for word in words:
                clean_word = re.sub(r'[^\w\s]', '', word).lower()
                if clean_word not in ['add', 'to', 'cart', 'put', 'in', 'the', 'a', 'an']:
                    item_words.append(clean_word)
            
            item_name = ' '.join(item_words) if item_words else None
            
            return {
                "action": "add",
                "item_name": item_name,
                "quantity": 1
            }
        
        elif any(word in message_lower for word in ['remove', 'delete', 'take out']):
            return {
                "action": "remove",
                "item_name": None,
                "quantity": 1
            }
        
        else:
            return {
                "action": "view",
                "item_name": None,
                "quantity": 1
            }

    def generate_greeting(self) -> str:
        """Generate a friendly greeting"""
        greetings = [
            "Hello! I'm your AI food ordering assistant. I can help you find delicious food for any day of the week, add items to your cart, and place orders. What can I help you with today?",
            "Hi there! Ready to order some amazing food? I can help you search our menu, manage your cart, and place orders for any day you'd like. What are you craving?",
            "Welcome to AI Food Ordering! I'm here to help you discover great food and make ordering super easy. Tell me what you're in the mood for!"
        ]
        return random.choice(greetings)

    def generate_help_response(self) -> str:
        """Generate help information"""
        return """I'm your AI food ordering assistant! Here's what I can help you with:

🔍 **Search for Food**: Say "I want pizza" or "show me Italian food"
🛒 **Manage Cart**: Say "add to cart", "show my cart", or "remove item"  
📅 **Select Day**: Tell me which day you want delivery like "for Monday" or "next Friday"
📦 **Place Orders**: When ready, say "place order" or "checkout"

I can help you find food for any day of the week and manage multiple orders. Just tell me what you're craving!

What would you like to do?"""

    def generate_search_response(self, query: str, items: List[Dict]) -> str:
        """Generate response for food search"""
        if not items:
            return f"I couldn't find any items matching '{query}'. Would you like me to show you our full menu or search for something else?"
        
        response = f"I found these great options for '{query}':\n\n"
        for i, item in enumerate(items[:5], 1):
            response += f"{i}. {item['name']} - ${item['price']:.2f}\n   {item['description']}\n\n"
        
        responses_endings = [
            "Would you like to add any of these to your cart? Just tell me the name or number!",
            "These all look delicious! Which one would you like to add to your cart?",
            "Great choices! Let me know which one catches your eye and I'll add it to your cart."
        ]
        
        response += random.choice(responses_endings)
        return response

    def generate_cart_response(self, action: str, item_name: str = None, cart: List[Dict] = None, success: bool = True) -> str:
        """Generate response for cart actions"""
        if action == "add" and success:
            enthusiasm = random.choice([
                "Great choice!",
                "Excellent!",
                "Perfect!",
                "Nice pick!"
            ])
            if cart:
                total = sum(item['price'] * item['quantity'] for item in cart)
                return f"{enthusiasm} Added {item_name} to your cart! Total so far: ${total:.2f}"
            return f"{enthusiasm} Added {item_name} to your cart!"
        
        elif action == "add" and not success:
            return f"I couldn't find '{item_name}' in our menu. Please try a different name or search again."
        
        elif action == "view":
            if cart and len(cart) > 0:
                response = "Your current cart:\n\n"
                total = 0
                for item in cart:
                    item_total = item['price'] * item['quantity'] 
                    response += f"• {item['quantity']} x {item['name']} - ${item_total:.2f}\n"
                    total += item_total
                response += f"\nTotal: ${total:.2f}\n\nWhich day would you like this delivered?"
                return response
            else:
                return "Your cart is empty. Search for some delicious food to add!"
        
        return "I'm not sure what you'd like to do with your cart. You can say 'add [item name]', 'remove [item name]', or 'show my cart'."

    def generate_day_response(self, day: str) -> str:
        """Generate response for day selection"""
        enthusiasm = random.choice([
            "Perfect!",
            "Great choice!",
            "Sounds good!",
            "Excellent!"
        ])
        
        day_display = day.replace('_', ' ').title()
        return f"{enthusiasm} I'll set your delivery for {day_display}. Your cart is ready to order. Would you like to place this order?"

    def generate_order_response(self, success: bool, order_number: str = None, total: float = None, day: str = None) -> str:
        """Generate response for order placement"""
        if success:
            return f"""🎉 Order placed successfully!

Order Number: {order_number}
Delivery Day: {day.title()}
Total: ${total:.2f}
Status: Confirmed

Your delicious food will be prepared and delivered. You can track your order status anytime!

Is there anything else I can help you with today?"""
        else:
            return "I encountered an error while placing your order. Please make sure you have items in your cart and have selected a delivery day, then try again."

# Global instance
simple_ai = SimpleFoodAI()