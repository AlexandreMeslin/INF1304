#!/usr/bin/env python3
'''
Simulação visual do protocolo Paxos com falhas em Python
Autor: Meslin
'''
import threading
import time
import random
import matplotlib.pyplot as plt
import queue
import inspect

# ==================
# ===== CONFIG =====
# ==================
NUM_ACCEPTORS = 5
MAJORITY = NUM_ACCEPTORS // 2 + 1
FAIL_PROB = 0.2     # Probabilidade de falha de um Acceptor (0.0 a 1.0)
MESSAGE_DELAY = (0.3, 1.0)
DELAY_MULTIPLIER = 1  # Multiplicador de atraso para simulação mais lenta ou mais rápida

# ===== VISUAL =====
plt.ion()
fig, ax = plt.subplots(figsize=(8, 5))
plt.title("Simulação Paxos — com falhas", fontsize=14)
ax.set_xlim(0, 10)
ax.set_ylim(0, 10)
ax.axis("off")

proposer_points = []
acceptor_points = []

# Cores por estado
COLORS = {
    "idle":     "lightgray",
    "prepare":  "dodgerblue",
    "promise":  "gold",
    "accepted": "limegreen",
    "failed":   "red",
}

# =============================
# ===== Variáveis Globais =====
# =============================
ui_queue = queue.Queue()

def LINE():
    '''
    Retorna o número da linha de código onde a função foi chamada.
    Semelhante ao __LINE__ do C/C++.

    :return: número da linha de código
    '''
    return inspect.currentframe().f_back.f_lineno

def schedule_ui_update(func):
    '''
    Agenda uma atualização da UI para ser processada no thread principal

    :param func: função que atualiza a UI
    '''
    ui_queue.put(func)
    return

def update_plot():
    '''
    Atualiza o gráfico processando a fila de atualizações da UI
    '''
    while not ui_queue.empty():
        func = ui_queue.get()
        func()
    plt.pause(0.01)
    return

def draw_node(x, y, label, color):
    '''
    Desenha um nó (Proposer ou Acceptor) na posição (x, y)
    x: coordenadas
    y: coordenadas
    label: texto do nó
    color: cor do nó
    Retorna o círculo desenhado
    '''
    circle = plt.Circle((x, y), 0.4, color=color, ec="black", lw=1.2)
    ax.add_patch(circle)
    ax.text(x, y, label, ha="center", va="center", fontsize=10, fontweight="bold")
    return circle

# ====================
# ===== ACCEPTOR =====
# ====================
class Acceptor:
    def __init__(self, id, learner):
        '''
        Construtor
        id: ID do Acceptor
        learner: instância de Learner
        '''
        self.id = id
        self.lock = threading.Lock()
        self.promised_n = None
        self.accepted_n = None
        self.accepted_value = None
        self.failed = random.random() < FAIL_PROB   # Determina se o Acceptor falhará
        self.learner = learner
        self.circle = draw_node(2 + id * 1.2, 3, f"A{id}", COLORS["failed" if self.failed else "idle"])
        acceptor_points.append(self.circle)
        print(f"\033[95m[ACPT {LINE()}] Acceptor {self.id} criado {'(falha)' if self.failed else ''}\033[0m")
        return

    def receive_prepare(self, n: int):
        '''
        Recebe uma solicitação de preparação

        :param n: número da proposta
        '''
        print(f"\033[96m[ACPT {LINE()}] A{self.id} recebe prepare n={n} {'Já prometido' if self.promised_n is not None else 'Aceito'}\033[0m")
        if self.failed:
            print(f"\033[91m[ACPT {LINE()}] A{self.id} falhou (ignora prepare)\033[0m")
            return None
        with self.lock:
            # Se o número da proposta é maior que o prometido, atualiza e retorna o estado aceito
            if self.promised_n is None or n > self.promised_n:
                self.promised_n = n     # Atualiza o número prometido
                response = (self.accepted_n, self.accepted_value)
                print(f'\033[91m[ACPT] A{self.id} prometeu aceitar {self.promised_n}\033[0m]')
            else:
                return None
        schedule_ui_update(lambda: self.circle.set_color(COLORS["promise"]))
        return response

    def receive_accept(self, sender_id: int, n: int, value: str):
        '''
        Recebe uma solicitação de aceitação
        
        :param sender_id: ID do remetente
        :param n: número da proposta
        :param value: valor a ser aceito
        :return: True se o Acceptor aceitou a proposta, False, caso contrário
        '''
        if self.failed:
            return False
        print(f"\033[96m[ACPT {LINE()}] A{self.id} recebe accept de P{sender_id} (n={n}, value={value})\033[0m")
        with self.lock:
            # Verifica se já prometeu
            if self.promised_n is not None and n < self.promised_n:
                # Já prometeu a um valor de proposta maior - recusa a proposta
                return False
            # A proposta atual é a 1a ou melhor que a já existente
            if self.promised_n is None:
                print(f'\033[91m[ACPT] recebeu a 1a proposta\033[0m')
            else:
                print(f'\033[91m[ACPT] recebeu proposta {n} melhor do que a prometida {self.promised_n}\033[0m')
            self.promised_n = n
            self.accepted_n = n
            self.accepted_value = value
        schedule_ui_update(lambda: self.circle.set_color(COLORS["accepted"]))
        self.learner.receive_accept(self.id, n, value)
        return True

# ===================
# ===== LEARNER =====
# ===================
class Learner:
    def __init__(self):
        '''
        Construtor
        '''
        self.votes = {}
        self.consensus_value = None
        self.lock = threading.Lock()
        print(f"\033[95m[LEARN {LINE()}] Learner criado\033[0m")
        return

    def receive_accept(self, aid, n, value):
        '''
        Recebe um voto de um Acceptor
        : param aid: ID do Acceptor
        : param n: número da proposta
        : param value: valor aceito
        1. Conta o número de vezes que cada (n, value) foi aceito
        2. Se algum (n, value) atingir a maioria, define consensus_value
        3. Atualiza a cor dos nós na visualização
        4. Imprime o consenso atingido
        5. Ignora se o consenso já foi atingido
        6. Atualiza o gráfico
        '''
        learned = False
        with self.lock:
            if self.consensus_value is not None:
                return
            key = (n, value)
            if key not in self.votes:
                self.votes[key] = set()
            self.votes[key].add(aid)
            if len(self.votes[key]) >= MAJORITY:
                self.consensus_value = value
                learned = True
        if learned:
            print(f"\033[92m[LEARN {LINE()}] Consenso atingido: {value}\033[0m")
        return

# ====================
# ===== PROPOSER =====
# ====================
class Proposer(threading.Thread):
    def __init__(self, id, value, acceptors):
        '''
        Construtor
        id: ID do Proposer
        value: valor a ser proposto
        acceptors: lista de Acceptors
        '''
        super().__init__()
        self.id = id
        self.value = value
        self.acceptors = acceptors
        self.n = id * 10 + random.randint(1, 9)
#        self.circle = draw_node(2 + id * 2.5, 8, f"P{id}", COLORS["idle"])
        self.circle = draw_node(id * 2.5, 8, f"P{id}", COLORS["idle"])
        #self.circle = draw_node(0 + id * 1, 8, f"P{id}", COLORS["idle"])

        proposer_points.append(self.circle)
        print(f"\033[94m[PROP {LINE()}] Proposer {self.id} criado com valor '{self.value}' (n={self.n})\033[0m")
        return

    def run(self):
        '''
        Executa o Proposer
        '''
        time.sleep(random.uniform(0.2*self.id, 0.8*self.id) * DELAY_MULTIPLIER)
        schedule_ui_update(lambda: self.circle.set_color(COLORS["prepare"]))
        print(f"\033[96m[PROP {LINE()}] P{self.id} propõe {self.value} (n={self.n})\033[0m")

        # Fase 1 — Prepare
        promises = []
        for i in range(len(self.acceptors)):
            a = self.acceptors[(i+self.id) % len(self.acceptors)]  # Distribui as mensagens de forma diferente para cada Proposer
            time.sleep(random.uniform(*MESSAGE_DELAY) * DELAY_MULTIPLIER)
            print(f"\033[98m[PROP {LINE()}] P{self.id} envia prepare para A{a.id} (n={self.n})\033[0m")
            r = a.receive_prepare(self.n)
            if r is not None:
                print(f"\033[97m[PROP {LINE()}] P{self.id} recebe promise de A{a.id}: {r}\033[0m")
                promises.append(r)
            else:
                print(f"\033[91m[PROP {LINE()}] P{self.id} não recebe promise de A{a.id}\033[0m")

        if len(promises) < MAJORITY:
            print(f"\033[91m[PROP {LINE()}] P{self.id} aborta (sem maioria de promises)\033[0m")
            schedule_ui_update(lambda: self.circle.set_color(COLORS["failed"]))
            return

        # Verifica se algum Acceptor já aceitou uma proposta
        accepted = [
            (n, value)
            for n, value in promises
            if n is not None
        ]

        # Adota o valor da proposta aceita com maior número
        if accepted:
            highest_n, highest_value = max(
                accepted,
                key=lambda item: item[0]
            )
            self.value = highest_value

            print(f"\033[93m[PROP {LINE()}] P{self.id} adota {self.value} da proposta n={highest_n}\033[0m")

        # Fase 2 — Accept
        accepted_count = 0
        for i in range(len(self.acceptors)):
            a = self.acceptors[(i+self.id) % len(self.acceptors)]
            time.sleep(random.uniform(*MESSAGE_DELAY) * DELAY_MULTIPLIER)
            print(f"\033[98m[PROP {LINE()}] P{self.id} envia accept para A{a.id} (n={self.n}, value={self.value})\033[0m")
            if a.receive_accept(self.id, self.n, self.value):
                accepted_count += 1

        if accepted_count >= MAJORITY:
            #ui_queue.put(lambda: self.circle.set_color(COLORS["accepted"]))
            schedule_ui_update(lambda: self.circle.set_color(COLORS["accepted"]))
            print(f"\033[92m[PROP {LINE()}] P{self.id} proposta aceita pela maioria ({self.value})\033[0m")
        else:
            schedule_ui_update(lambda: self.circle.set_color(COLORS["failed"]))
            print(f"\033[93m[PROP {LINE()}] P{self.id} falhou (não atingiu maioria)\033[0m")
        return

# ================
# ===== MAIN =====
# ================
if __name__ == "__main__":
    # ===== VISUAL =====
    plt.ion()
    fig, ax = plt.subplots(figsize=(8, 5))
    plt.title(f"Simulação Paxos — com falhas (N={NUM_ACCEPTORS}, Majority={MAJORITY})", fontsize=14)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")

    proposer_points = []
    acceptor_points = []

    print('\033[95m[LEARN] Instanciando Learners\033[0m')
    learner = Learner()
    print("\033[95m[ACPT] Instanciando Acceptors\033[0m")
    acceptors = [Acceptor(i, learner) for i in range(1, NUM_ACCEPTORS + 1)]
    print("\033[94m[PROP] Instanciando Proposers\033[0m")
    proposers = [
        Proposer(1, "Valor-A", acceptors),
        Proposer(2, "Valor-B", acceptors),
        Proposer(3, "Valor-C", acceptors),
    ]

    # legenda de cores
    legend_elements = [
        plt.Line2D([0], [0], marker='o', color='w', label='Idle', markerfacecolor=COLORS["idle"], markersize=10),
        plt.Line2D([0], [0], marker='o', color='w', label='Prepare', markerfacecolor=COLORS["prepare"], markersize=10),
        plt.Line2D([0], [0], marker='o', color='w', label='Promise', markerfacecolor=COLORS["promise"], markersize=10),
        plt.Line2D([0], [0], marker='o', color='w', label='Accepted', markerfacecolor=COLORS["accepted"], markersize=10),
        plt.Line2D([0], [0], marker='o', color='w', label='Failed', markerfacecolor=COLORS["failed"], markersize=10)
    ]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=10)

    plt.draw()

    print("\033[94m[PROP] Iniciando proposers\033[0m")
    for p in proposers:
        p.start()

    # Thread principal processa os eventos gráficos
    while any(p.is_alive() for p in proposers):
        update_plot()
        time.sleep(0.05)

    for p in proposers:
        p.join()

    # Processa os últimos eventos pendentes
    update_plot()

    print("\n==== Resultado final ====")
    print(f"[LINE()] Resultado final: {learner.consensus_value}")
    if learner.consensus_value is not None:
        print(f"Consenso atingido: {learner.consensus_value}")
    else:
        print("Nenhum consenso atingido (falhas demais).")

    plt.ioff()
    plt.show()
