"""
Test Node.js installation and environment
"""

import subprocess
import sys
import os
import shutil

def run_command(cmd, description):
    """Run a command and print its output"""
    print(f"\n=== {description} ===")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error: {e}")
        print(f"STDERR: {e.stderr}")
        return False
    except FileNotFoundError as e:
        print(f"Command not found: {e}")
        return False

def find_executable(name):
    """Find an executable in PATH"""
    path = shutil.which(name)
    print(f"{name} path: {path}")
    return path

def main():
    """Main test function"""
    print("=== Node.js Environment Test ===")
    
    # Check environment variables
    print("\n=== Environment Variables ===")
    print(f"PATH: {os.environ.get('PATH', 'Not set')}")
    print(f"NVM_DIR: {os.environ.get('NVM_DIR', 'Not set')}")
    print(f"NODE_PATH: {os.environ.get('NODE_PATH', 'Not set')}")
    
    # Find executables
    print("\n=== Executable Locations ===")
    node_path = find_executable("node")
    npm_path = find_executable("npm")
    npx_path = find_executable("npx")
    
    # Check Node.js and npm versions
    if node_path:
        run_command(["node", "--version"], "Node.js Version")
    
    if npm_path:
        run_command(["npm", "--version"], "npm Version")
    
    if npx_path:
        run_command(["npx", "--version"], "npx Version")
    
    # Check global npm packages
    if npm_path:
        run_command(["npm", "list", "-g", "--depth=0"], "Global npm Packages")
    
    # Check npm global bin directory
    if npm_path:
        run_command(["npm", "bin", "-g"], "npm Global bin Directory")
    
    # Try to find nvm
    print("\n=== NVM Information ===")
    nvm_dir = os.environ.get('NVM_DIR', os.path.expanduser('~/.nvm'))
    print(f"Looking for NVM in: {nvm_dir}")
    if os.path.exists(nvm_dir):
        print(f"NVM directory exists at: {nvm_dir}")
        run_command(["ls", "-la", nvm_dir], "NVM Directory Contents")
    else:
        print("NVM directory not found")
    
    # Check for youtube-po-token-generator
    print("\n=== YouTube PO Token Generator ===")
    if npm_path:
        run_command(["npm", "list", "-g", "youtube-po-token-generator"], "youtube-po-token-generator Installation")

if __name__ == "__main__":
    main() 