# SmartSchedule AI

This checkout is a backend prototype. It requires the missing API router, request schemas, user models, and frontend before a fresh checkout can run the setup below.

An Intelligent Timetable Generation System aligned with NEP 2020 for Multidisciplinary Education Structures.

## 🚀 Features

- **NEP 2020 Compliant**: Supports Major, Minor, SEC, AEC, VAC structures
- **AI-Powered Optimization**: Hybrid Quantum-Classical optimization algorithms
- **Smart Conflict Resolution**: Automatic detection and resolution of scheduling conflicts
- **Multi-Stakeholder Support**: Dedicated portals for students, faculty, and administrators
- **Real-time Updates**: WebSocket-based live updates
- **Advanced Analytics**: Comprehensive reporting and insights

## 🛠️ Tech Stack

- **Backend**: FastAPI (Python)
- **Frontend**: React.js with TypeScript
- **Database**: PostgreSQL with Redis cache
- **AI/ML**: PyTorch, TensorFlow, Optuna
- **Optimization**: OR-Tools, Gurobi, PuLP
- **Deployment**: Docker, Kubernetes

## 🚀 Getting Started

### Prerequisites

- Python 3.9+
- Node.js 16+
- PostgreSQL 13+
- Redis 6+

### Installation

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd smart-schedule-ai
   ```

2. Set up the backend:
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Set up the frontend:
   ```bash
   cd ../frontend
   npm install
   ```

4. Configure environment variables:
   - Copy `.env.example` to `.env` and update the values

5. Run the application:
   ```bash
   # In backend directory
   uvicorn main:app --reload
   
   # In frontend directory
   npm start
   ```

## 📚 Project Structure

```
smart-schedule-ai/
├── backend/                 # Backend server
│   ├── app/                 # Application code
│   │   ├── api/             # API endpoints
│   │   ├── core/            # Core functionality
│   │   ├── db/              # Database models and migrations
│   │   ├── services/        # Business logic
│   │   └── utils/           # Utility functions
│   ├── tests/               # Backend tests
│   └── requirements.txt     # Python dependencies
│
├── frontend/                # Frontend application
│   ├── public/              # Static files
│   └── src/                 # React application
│       ├── components/      # Reusable components
│       ├── pages/           # Page components
│       ├── services/        # API services
│       └── utils/           # Utility functions
│
├── docs/                    # Documentation
└── docker/                  # Docker configuration
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🤝 Contributing

Contributions are welcome! Please read our [contributing guidelines](CONTRIBUTING.md) to get started.
