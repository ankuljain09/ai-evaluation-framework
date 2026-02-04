#!/bin/bash

# Define Colors for pretty output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${YELLOW}==============================================${NC}"
echo -e "${YELLOW}       🤖 AGENT CI/CD PIPELINE START          ${NC}"
echo -e "${YELLOW}==============================================${NC}"

# 1. Install Dependencies (Optional, good for fresh environments)
# echo "Installing dependencies..."
# pip install -r requirements.txt -q

# 2. Run Evaluation
echo -e "\n${YELLOW}[STEP 1] Running Evaluation Framework...${NC}"
python3 1_evaluate.py
EVAL_STATUS=$?

if [ $EVAL_STATUS -ne 0 ]; then
    echo -e "${RED}❌ Evaluation script failed/crashed. Pipeline Aborted.${NC}"
    exit 1
fi

# 3. Run Decision Matrix (Go / No-Go)
echo -e "\n${YELLOW}[STEP 2] Checking Decision Criteria (Go/No-Go)...${NC}"
python3 2_decision.py
DECISION_STATUS=$?

# 4. Check Decision
if [ $DECISION_STATUS -eq 0 ]; then
    # EXIT CODE 0 = GO
    echo -e "\n${GREEN}>>> STATUS: GO! Starting Deployment...${NC}"
    
    # 5. Run Deployment
    echo -e "\n${YELLOW}[STEP 3] Deploying Agent...${NC}"
    python3 3_deploy.py
    
    echo -e "\n${GREEN}✨ Pipeline Completed Successfully!${NC}"
    
else
    # EXIT CODE 1 = NO-GO
    echo -e "\n${RED}>>> STATUS: NO-GO. Deployment Skipped.${NC}"
    echo -e "Please review 'evaluation_report.csv' and improve the agent instructions."
    exit 1
fi