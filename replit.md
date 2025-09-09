# Overview

This is a multi-user AI-powered food ordering chatbot system built with Python, FastAPI, LangGraph, and PostgreSQL. Users can search for food items, manage their cart for specific days of the week, and place orders through an intelligent conversational interface. The system supports large-scale concurrent requests with async processing and provides both a web-based chat interface and comprehensive REST API endpoints. The AI agent uses both rule-based pattern matching and can be extended with LLM integration for sophisticated natural language processing.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Backend Architecture
- **Framework**: FastAPI with Python 3.x
- **Database**: PostgreSQL with SQLAlchemy ORM for data persistence
- **Authentication**: JWT-based authentication with bcrypt password hashing
- **Session Management**: In-memory session storage for conversation state tracking

## AI Agent Design
- **Primary Agent**: Simple rule-based AI system (`simple_ai.py`) using pattern matching for intent classification
- **Advanced Agent**: LangGraph-based agent (`ai_agent.py`) with state management for complex workflows
- **Intent Classification**: Handles search, cart management, day selection, ordering, and help requests
- **Conversation Flow**: Stateful conversations with session persistence

## Data Models
- **User Management**: Users, sessions, and authentication tokens
- **Food Catalog**: Food items organized by categories with pricing
- **Shopping Cart**: Temporary storage for user selections
- **Order Management**: Order tracking with status updates and day-based scheduling

## API Structure
- **Authentication Endpoints**: User registration, login, and session management
- **Chat Interface**: Real-time message processing with session continuity
- **Food Catalog**: Search and browse food items by category
- **Cart Management**: Add, remove, and modify cart items
- **Order Processing**: Place orders with delivery day selection

## Frontend Architecture
- **Client Interface**: Single-page HTML application with vanilla JavaScript
- **Real-time Communication**: HTTP-based chat interface with session management
- **Responsive Design**: Mobile-friendly interface with CSS3 styling

# External Dependencies

## Required Services
- **PostgreSQL Database**: Primary data storage for users, food items, carts, and orders
- **Ollama (Optional)**: Local LLM service for advanced natural language processing (configurable endpoint)

## Python Libraries
- **FastAPI**: Web framework and API development
- **SQLAlchemy**: Database ORM and connection management
- **LangChain/LangGraph**: AI agent framework for conversation management
- **Pydantic**: Data validation and serialization
- **Jose/PyJWT**: JWT token handling for authentication
- **Passlib**: Password hashing and verification
- **HTTPX**: Async HTTP client for external service communication
- **Uvicorn**: ASGI server for running the application

## Optional Integrations
- **Ollama LLM Service**: Can be integrated for more sophisticated natural language understanding
- **External Payment Systems**: Architecture supports future payment gateway integration
- **Delivery Services**: Order management system designed for delivery service integration