"""Rule studies now consume the shared environment/rule registry."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from environments.rule_study import main
if __name__=='__main__':main()
