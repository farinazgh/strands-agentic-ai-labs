export AWS_REGION=us-east-1
export AWS_DEFAULT_REGION=us-east-1
export AWS_CLI_OUTPUT_ENCODING=UTF-8

agentcore create --name CourseAgent --project-name CourseDemo --framework Strands --model-provider Bedrock --language Python --memory none --build CodeZip --defaults

cp lambda-deployment/customer_service_tools.py CourseDemo/app/CourseAgent/

mkdir -p CourseDemo/app/CourseAgent/skills

cp -R lambda-deployment/skills/. CourseDemo/app/CourseAgent/skills/

cd CourseDemo


cp lambda-deployment/customer_service_tools.py CourseDemo/app/CourseAgent/

mkdir -p CourseDemo/app/CourseAgent/skills

cp -R lambda-deployment/skills/. CourseDemo/app/CourseAgent/skills/

cd CourseDemo

agentcore status

SESSION_1=$(python -c 'import uuid; print(uuid.uuid4())')

agentcore invoke --session-id "$SESSION_1" "My customer ID is C-1001. Show my order history."
agentcore invoke --session-id "$SESSION_1" "What is my customer ID?"


SESSION_2=$(python -c 'import uuid; print(uuid.uuid4())')

agentcore invoke --session-id "$SESSION_2" "What is my customer ID?"

aws logs describe-log-groups --log-group-name-prefix /aws/bedrock-agentcore --region us-east-1 --query 'logGroups[].logGroupName'

MSYS_NO_PATHCONV=1 aws logs describe-log-groups --log-group-name-prefix /aws/bedrock-agentcore --region us-east-1 --query 'logGroups[].logGroupName'

export AWS_CLI_OUTPUT_ENCODING=UTF-8

MSYS_NO_PATHCONV=1 aws logs tail /aws/bedrock-agentcore/runtimes/CourseDemo_CourseAgent-LnXHSJ7TB9-DEFAULT --region us-east-1 --since 1h > agentcore-runtime-logs.txt
agentcore invoke --session-id "$SESSION_1" "Activate the order-tracking skill and explain my delivery status."

MSYS_NO_PATHCONV=1 aws logs tail /aws/bedrock-agentcore/runtimes/CourseDemo_CourseAgent-LnXHSJ7TB9-DEFAULT --log-stream-names "runtime-logs-$SESSION_1" --region us-east-1 --since 15m