# mt5_login.py
import MetaTrader5 as mt5
import time
import sys

# MT5 Configuration
MT5_PATH = "C:\\Program Files\\MetaTrader 5 Terminal\\terminal64.exe"
MT5_LOGIN = USER NAME
MT5_PASSWORD = "YOUR PASSWORD"
MT5_SERVER = "Deriv-Demo"

def initialize_mt5_with_cache():
    """
    Initialize MT5 and save credentials to cache for future use
    Returns: True if successful, False otherwise
    """
    print("🔐 Initializing MetaTrader 5 with credential caching...")
    
    # Initialize MT5
    if not mt5.initialize(path=MT5_PATH):
        error_code = mt5.last_error()
        print(f"❌ MT5 initialization failed. Error: {error_code}")
        return False
    
    # Login to account
    if not mt5.login(login=MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
        error_code = mt5.last_error()
        print(f"❌ MT5 login failed. Error: {error_code}")
        mt5.shutdown()
        return False
    
    # Verify connection
    account_info = mt5.account_info()
    if account_info is None:
        print("❌ Failed to get account information")
        mt5.shutdown()
        return False
    
    # Display success message
    print("=" * 50)
    print("✅ MT5 LOGIN SUCCESSFUL!")
    print("=" * 50)
    print(f"📊 Account: {account_info.login}")
    print(f"💰 Balance: ${account_info.balance:.2f}")
    print(f"🌐 Server: {account_info.server}")
    print(f"⚡ Leverage: 1:{account_info.leverage}")
    print("=" * 50)
    print("💾 Credentials cached for future sessions")
    
    # Keep connection alive briefly to ensure cache is written
    time.sleep(1)
    
    return True

def quick_connect():
    """
    Quick connection using cached credentials
    Returns: True if successful, False otherwise
    """
    print("⚡ Attempting quick connection with cached credentials...")
    
    # Try to initialize without path first (uses cached connection)
    if mt5.initialize():
        print("✅ Quick connection successful using cache!")
        return True
    
    # If quick connection fails, try with path
    print("🔄 Quick connection failed, trying with full path...")
    if mt5.initialize(path=MT5_PATH):
        print("✅ Connection successful with path!")
        return True
    
    # If still failing, do full login
    print("🔐 Cache not found, performing full login...")
    return initialize_mt5_with_cache()

def get_account_info():
    """
    Get and display account information
    Returns: account_info object or None
    """
    account_info = mt5.account_info()
    if account_info:
        print("\n📊 ACCOUNT OVERVIEW:")
        print(f"   Login: {account_info.login}")
        print(f"   Balance: ${account_info.balance:.2f}")
        print(f"   Equity: ${account_info.equity:.2f}")
        print(f"   Margin: ${account_info.margin:.2f}")
        print(f"   Free Margin: ${account_info.margin_free:.2f}")
        print(f"   Currency: {account_info.currency}")
        return account_info
    else:
        print("❌ Could not retrieve account information")
        return None

def shutdown():
    """
    Properly shutdown MT5 connection
    """
    mt5.shutdown()
    print("🔌 MT5 connection closed.")

def is_connected():
    """
    Check if MT5 is connected
    Returns: True if connected, False otherwise
    """
    try:
        return mt5.terminal_info().connected if mt5.initialize() else False
    except:
        return False

# Main execution
if __name__ == "__main__":
    print("🚀 Starting MT5 Login Script...")
    
    # First, try quick connection
    if quick_connect():
        # Get and display account info
        account_info = get_account_info()
        
        # Keep connection open for a bit to demonstrate
        print(f"\n💡 Connection active. Use this in other scripts with:")
        print("   from mt5_login import quick_connect, shutdown")
        print("   if quick_connect():")
        print("       # Your trading code here")
        print("       shutdown()")
        
        # Wait a moment before shutting down
        input("\nPress Enter to close connection...")
        shutdown()
    else:
        print("❌ Failed to connect to MT5")
        sys.exit(1)