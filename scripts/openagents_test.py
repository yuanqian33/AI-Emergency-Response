import os
import time
from openagents.agents.worker_agent import WorkerAgent
from openagents.models.agent_config import AgentConfig
from openagents.models.event_context import ChannelMessageContext, EventContext
from test_hybrid_single import test_single_query
 
class AIAssistant(WorkerAgent):
    """An AI-powered assistant agent"""

    # default_agent_id的值为随机值,使用时间戳作为后缀
    default_agent_id = "rag-text2sql-agent-new" + str(time.time())
    default_channels = ["#general"]

    async def on_startup(self):
        ws = self.workspace()
        await ws.channel("general").post("Hello from Charlie!")

    async def on_direct(self, context: EventContext):
        ws = self.workspace()
        print(f"on_direct:context.text: {context.text} ") 
        result = test_single_query(context.text)
        await ws.agent(context.source_id).send(result['answer'])
    
    async def on_channel_post(self, context: ChannelMessageContext):
        task_instruction = "If the message is about weather, check weather report and reply"
        await self.run_agent(
            context=context,
            instruction=task_instruction
        )

if __name__ == "__main__":
    
    # 2、创建AIAssistant智能体
    agent = AIAssistant()

    # 3、启动智能体
    agent.start(
       url="grpcs://openagents-nddlvjxq-grpc.sealoshzh.site:443"
    )
    agent.wait_for_stop()