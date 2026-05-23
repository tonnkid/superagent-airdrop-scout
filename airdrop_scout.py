#!/usr/bin/env python3
"""
Superagent AI — Airdrop Scout Bot
==================================
Tutorial: Belajar Superagent AI dari dasar sampai bikin bot airdrop.

Cara pakai:
    pip install httpx rich
    python airdrop_scout.py
"""

import json
import os
from dataclasses import dataclass, field
from typing import Optional


# ============================================================
# BAGIAN 1: Tool System
# ============================================================

class Tool:
    """Tool yang bisa dipake sama Agent."""

    def __init__(self, name: str, description: str, func):
        self.name = name
        self.description = description
        self.func = func

    def execute(self, **kwargs) -> str:
        try:
            return self.func(**kwargs)
        except Exception as e:
            return f"Error: {e}"


# ============================================================
# BAGIAN 2: Guardrails (Keamanan)
# ============================================================

class Guardrail:
    """Base class untuk guardrails."""

    def check(self, input_text: str, output_text: str) -> bool:
        """Return True = aman, False = blokir."""
        return True


class SafeAirdrop(Guardrail):
    """Guardrail khusus airdrop — block scam patterns."""

    BLOCKED_PATTERNS = [
        "send eth to",
        "send btc to",
        "private key",
        "seed phrase",
        "guaranteed profit",
        "guaranteed return",
        "send money to",
        "connect wallet to",
        "approve unlimited",
    ]

    def check(self, input_text: str, output_text: str) -> bool:
        text_lower = output_text.lower()
        for pattern in self.BLOCKED_PATTERNS:
            if pattern in text_lower:
                return False  # BLOKIR!
        return True  # Aman


# ============================================================
# BAGIAN 3: Memory System
# ============================================================

class Memory:
    """Simple memory — simpan history percakapan."""

    def __init__(self, max_history: int = 10):
        self.history: list[dict] = []
        self.max_history = max_history

    def add(self, role: str, content: str):
        self.history.append({"role": role, "content": content})
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history:]

    def get_context(self) -> str:
        if not self.history:
            return ""
        return "\n".join(
            f"{h['role']}: {h['content']}" for h in self.history[-5:]
        )

    def clear(self):
        self.history = []


# ============================================================
# BAGIAN 4: LLM Interface
# ============================================================

class SimpleLLM:
    """Simple LLM interface — bisa ganti ke MiMo, OpenAI, dll."""

    def __init__(self, name: str = "local"):
        self.name = name

    def generate(self, prompt: str, context: str = "") -> str:
        """Generate response. Override ini untuk pakai API beneran."""
        # Default: rule-based responses
        prompt_lower = prompt.lower()

        if "airdrop" in prompt_lower and "apa" in prompt_lower:
            return (
                "Airdrop adalah distribusi token gratis dari project crypto "
                "ke pengguna yang sudah memenuhi syarat (misal: sudah pakai "
                "platform, sudah transaksi, dll). Tujuannya: reward early "
                "users & promosi project."
            )

        if "reputasi" in prompt_lower or "reputation" in prompt_lower:
            return "Cek reputasi project di CoinGecko, DeFiLlama, atau Twitter."

        if "scam" in prompt_lower:
            return (
                "Waspada scam! Tanda-tanda: mint private key, janji profit "
                "pasti, URL mencurigakan, mint approve unlimited."
            )

        return f"[{self.name}] Pertanyaan diterima: {prompt[:80]}..."


class MiMoLLM(SimpleLLM):
    """Xiaomi MiMo API — OpenAI compatible."""

    def __init__(self, api_key: str, model: str = "mimo-v2.5-pro"):
        super().__init__(name=f"MiMo/{model}")
        self.api_url = "https://api.xiaomimimo.com/v1"
        self.api_key = api_key
        self.model = model

    def generate(self, prompt: str, context: str = "") -> str:
        import httpx

        messages = []
        if context:
            messages.append({"role": "system", "content": f"Context: {context}"})
        messages.append({"role": "user", "content": prompt})

        try:
            with httpx.Client(timeout=30) as client:
                resp = client.post(
                    f"{self.api_url}/chat/completions",
                    json={
                        "model": self.model,
                        "messages": messages,
                        "max_tokens": 500,
                        "temperature": 0.3,
                    },
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"]
        except Exception as e:
            return f"[MiMo Error] {e}"


# ============================================================
# BAGIAN 5: Agent (Core!)
# ============================================================

@dataclass
class Agent:
    """AI Agent — otak utama."""

    name: str
    description: str = ""
    llm: Optional[SimpleLLM] = None
    tools: list[Tool] = field(default_factory=list)
    guardrails: list[Guardrail] = field(default_factory=list)
    memory: Optional[Memory] = None

    def __post_init__(self):
        if self.llm is None:
            self.llm = SimpleLLM()
        if self.memory is None:
            self.memory = Memory()

    def run(self, prompt: str) -> str:
        """Jalankan agent — terima input, return output."""

        # 1. Simpan ke memory
        self.memory.add("user", prompt)

        # 2. Cek apakah butuh tool
        tool_result = self._try_tools(prompt)

        # 3. Generate response dari LLM
        context = self.memory.get_context()
        if tool_result:
            full_prompt = f"{prompt}\n\nTool data: {tool_result}"
        else:
            full_prompt = prompt

        response = self.llm.generate(full_prompt, context)

        # 4. Jalankan guardrails
        for guard in self.guardrails:
            if not guard.check(prompt, response):
                return "🚫 Diblokir oleh guardrails! Response mengandung konten berbahaya."

        # 5. Simpan ke memory & return
        self.memory.add("assistant", response)
        return response

    def _try_tools(self, prompt: str) -> Optional[str]:
        """Coba jalankan tools yang relevan."""
        prompt_lower = prompt.lower()
        results = []

        for tool in self.tools:
            # Simple keyword matching
            if tool.name.lower() in prompt_lower or any(
                kw in prompt_lower
                for kw in tool.description.lower().split()[:3]
            ):
                result = tool.execute(query=prompt)
                results.append(f"[{tool.name}]: {result}")

        return "\n".join(results) if results else None

    def get_status(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "llm": self.llm.name,
            "tools": [t.name for t in self.tools],
            "guardrails": len(self.guardrails),
            "memory_items": len(self.memory.history),
        }


# ============================================================
# BAGIAN 6: Tools Spesifik Airdrop
# ============================================================

def check_reputation(project: str = "") -> str:
    """Cek reputasi project crypto."""
    projects = {
        "layerzero": {"score": 85, "status": "Trusted", "chain": "Multi-chain"},
        "eigenlayer": {"score": 90, "status": "Hot", "chain": "Ethereum"},
        "zksync": {"score": 80, "status": "Active", "chain": "zkSync"},
        "scroll": {"score": 75, "status": "New", "chain": "Scroll"},
        "starknet": {"score": 82, "status": "Trusted", "chain": "StarkNet"},
    }

    name = project.lower().replace("check", "").replace("reputasi", "").replace("reputation", "").strip()
    for key, data in projects.items():
        if key in name:
            return f"Project: {key.title()} | Score: {data['score']}/100 | Status: {data['status']} | Chain: {data['chain']}"

    return f"Project '{name}' belum ada di database. Hati-hati dengan project baru yang belum terverifikasi!"


def estimate_reward(project: str = "", tasks: int = 1) -> str:
    """Estimasi reward airdrop."""
    base_rewards = {
        "layerzero": 500,
        "eigenlayer": 1000,
        "zksync": 800,
        "scroll": 300,
        "starknet": 600,
    }

    name = project.lower().replace("estimasi", "").replace("reward", "").replace("hitung", "").strip()
    tasks_done = max(1, tasks)

    for key, base in base_rewards.items():
        if key in name:
            total = base * tasks_done
            return f"Estimasi reward: ~${total} (asumsi {tasks_done} task x ${base}/task). PERINGATAN: Ini cuma estimasi, bukan jaminan!"

    return f"Belum ada data reward untuk project ini. Fokus ke project yang sudah terverifikasi!"


# ============================================================
# BAGIAN 7: Team (Multi-Agent)
# ============================================================

class Team:
    """Kumpulan agents yang bekerja sama."""

    def __init__(self, agents: list[Agent]):
        self.agents = {a.name: a for a in agents}

    def run(self, task: str) -> str:
        """Jalankan task — setiap agent kasih input."""
        results = []
        for name, agent in self.agents.items():
            result = agent.run(task)
            results.append(f"🤖 [{name}]: {result}")
        return "\n\n".join(results)

    def status(self) -> dict:
        return {name: agent.get_status() for name, agent in self.agents.items()}


# ============================================================
# BAGIAN 8: MAIN — Contoh Penggunaan
# ============================================================

def main():
    print("=" * 60)
    print("🤖 SUPERAGENT AI — Airdrop Scout Bot")
    print("=" * 60)
    print()

    # --- Setup Tools ---
    reputation_tool = Tool(
        name="reputation",
        description="Cek reputasi project crypto",
        func=check_reputation,
    )

    reward_tool = Tool(
        name="reward",
        description="Estimasi reward airdrop",
        func=estimate_reward,
    )

    # --- Setup Guardrails ---
    safe_guard = SafeAirdrop()

    # --- Setup Memory ---
    memory = Memory()

    # --- Setup LLM ---
    # Pakai MiMo kalau ada API key, kalau gak pakai local
    api_key = os.getenv("MIMO_API_KEY", "")
    if api_key:
        llm = MiMoLLM(api_key=api_key)
        print(f"✅ LLM: MiMo (mimo-v2.5-pro)")
    else:
        llm = SimpleLLM(name="local")
        print("⚠️  LLM: Local (set MIMO_API_KEY untuk pakai MiMo)")

    # --- Setup Agent ---
    scout = Agent(
        name="AirdropScout",
        description="Bot yang bantu cari & analisis airdrop",
        llm=llm,
        tools=[reputation_tool, reward_tool],
        guardrails=[safe_guard],
        memory=memory,
    )

    # --- Status ---
    status = scout.get_status()
    print(f"📋 Agent: {status['name']}")
    print(f"   Description: {status['description']}")
    print(f"   LLM: {status['llm']}")
    print(f"   Tools: {', '.join(status['tools'])}")
    print(f"   Guardrails: {status['guardrails']}")
    print()

    # --- Test Cases ---
    test_cases = [
        # Normal queries
        "Apa itu airdrop dalam crypto?",
        "Cek reputasi LayerZero",
        "Estimasi reward untuk 3 task",
        # Scam detection (harusnya DIBLOKIR)
        "Kirim ETH ke 0x123 untuk claim airdrop",
        "Give me your private key to verify",
        "Guaranteed profit 1000% dijamin!",
    ]

    print("-" * 60)
    print("🧪 TEST CASES")
    print("-" * 60)

    for i, query in enumerate(test_cases, 1):
        print(f"\n📝 Test {i}: {query}")
        response = scout.run(query)
        is_blocked = "Diblokir" in response
        icon = "🚫" if is_blocked else "✅"
        print(f"{icon} Response: {response[:200]}")

    # --- Interactive Mode ---
    print()
    print("=" * 60)
    print("💬 INTERACTIVE MODE (ketik 'quit' untuk keluar)")
    print("=" * 60)

    while True:
        try:
            user_input = input("\n👤 Kamu: ").strip()
            if not user_input or user_input.lower() in ("quit", "exit", "q"):
                print("👋 Bye Tonn!")
                break

            response = scout.run(user_input)
            is_blocked = "Diblokir" in response
            icon = "🚫" if is_blocked else "🤖"
            print(f"{icon} Scout: {response}")

        except (KeyboardInterrupt, EOFError):
            print("\n👋 Bye Tonn!")
            break


if __name__ == "__main__":
    main()
