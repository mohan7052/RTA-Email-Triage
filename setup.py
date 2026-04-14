#!/usr/bin/env python
"""
Setup and initialization script for RTA Email Triage System
Run this after installation to validate the setup
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


def check_dependencies():
    """Check if all required packages are installed"""
    print("\n[1/4] Checking Dependencies...")
    print("-" * 50)
    
    required_packages = [
        'fastapi', 'uvicorn', 'pydantic', 'openai',
        'faiss', 'numpy', 'beautifulsoup4', 'langchain'
    ]
    
    missing = []
    for package in required_packages:
        try:
            __import__(package)
            print(f"✓ {package}")
        except ImportError:
            print(f"✗ {package} - NOT INSTALLED")
            missing.append(package)
    
    if missing:
        print(f"\n⚠️  Missing packages: {', '.join(missing)}")
        print("Run: pip install -r requirements.txt")
        return False
    
    print("\n✓ All dependencies installed!")
    return True


def check_configuration():
    """Check if configuration is properly set"""
    print("\n[2/4] Checking Configuration...")
    print("-" * 50)
    
    env_file = project_root / ".env"
    
    if not env_file.exists():
        print("✗ .env file not found")
        print("Create it with: cp .env.example .env")
        return False
    
    # Read .env
    env_vars = {}
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                env_vars[key] = value
    
    # Check critical variables
    critical_vars = ['OPENAI_API_KEY']
    
    for var in critical_vars:
        if var in env_vars and env_vars[var] != '':
            # Hide actual API key for security
            value = env_vars[var]
            display = value[:10] + "..." if len(value) > 10 else value
            print(f"✓ {var} is set ({display})")
        else:
            print(f"✗ {var} is NOT set")
            return False
    
    print("\n✓ Configuration looks good!")
    return True


def check_directories():
    """Check if required directories exist"""
    print("\n[3/4] Checking Directory Structure...")
    print("-" * 50)
    
    required_dirs = [
        'src', 'src/modules', 'src/api',
        'data', 'data/compliance_docs', 'data/vector_store',
        'tests', 'logs'
    ]
    
    all_exist = True
    for dir_path in required_dirs:
        full_path = project_root / dir_path
        if full_path.exists():
            print(f"✓ {dir_path}/")
        else:
            print(f"✗ {dir_path}/ - MISSING")
            full_path.mkdir(parents=True, exist_ok=True)
            print(f"  Created!")
    
    print("\n✓ All directories exist!")
    return True


def test_imports():
    """Test if modules can be imported"""
    print("\n[4/4] Testing Module Imports...")
    print("-" * 50)
    
    modules_to_test = [
        ('src.config', 'Configuration'),
        ('src.models', 'Models'),
        ('src.logger', 'Logger'),
        ('src.modules.preprocessing', 'Preprocessing'),
        ('src.modules.rag', 'RAG'),
        ('src.modules.llm', 'LLM'),
        ('src.modules.decision_engine', 'Decision Engine'),
        ('src.modules.orchestrator', 'Orchestrator'),
        ('src.api.app', 'FastAPI App'),
    ]
    
    failed = []
    for module_name, display_name in modules_to_test:
        try:
            __import__(module_name)
            print(f"✓ {display_name}")
        except Exception as e:
            print(f"✗ {display_name} - {str(e)[:50]}")
            failed.append((module_name, str(e)))
    
    if failed:
        print(f"\n⚠️  Failed to import {len(failed)} modules")
        for module, error in failed:
            print(f"  - {module}: {error[:100]}")
        return False
    
    print("\n✓ All modules imported successfully!")
    return True


def main():
    """Run all checks"""
    print("\n" + "="*50)
    print("RTA Email Triage System - Setup Validation")
    print("="*50)
    
    checks = [
        ("Dependencies", check_dependencies),
        ("Configuration", check_configuration),
        ("Directories", check_directories),
        ("Imports", test_imports),
    ]
    
    results = []
    for check_name, check_func in checks:
        try:
            result = check_func()
            results.append(result)
        except Exception as e:
            print(f"\n✗ Error during {check_name}: {str(e)}")
            results.append(False)
    
    # Summary
    print("\n" + "="*50)
    print("SETUP VALIDATION SUMMARY")
    print("="*50)
    
    if all(results):
        print("\n✓✓✓ All checks PASSED! ✓✓✓")
        print("\nNext Steps:")
        print("1. Load compliance documents:")
        print("   python tests/test_triage_system.py")
        print("\n2. Start API server:")
        print("   python main.py")
        print("\n3. Visit API docs:")
        print("   http://localhost:8000/docs")
        return 0
    else:
        print("\n✗ Some checks FAILED")
        print("Please fix the issues above and try again.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
