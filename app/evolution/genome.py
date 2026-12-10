from __future__ import annotations
from dataclasses import dataclass, asdict
import random
ACTIVATIONS = ("tanh", "relu", "sine")
@dataclass
class Genome:
    hidden_units: int
    activation: str
    learning_rate: float
    mutation_rate: float
    input_weights: list[list[float]]
    hidden_bias: list[float]
    output_weights: list[float]
    output_bias: float = 0.0
    generation: int = 0
    @classmethod
    def founder(cls, rng: random.Random, generation: int = 0):
        n=rng.randint(3,8)
        return cls(n,rng.choice(ACTIVATIONS),0.025,0.12,[[rng.uniform(-1,1)] for _ in range(n)],[rng.uniform(-.2,.2) for _ in range(n)],[rng.uniform(-1,1) for _ in range(n)],0.0,generation)
    def validate(self):
        if not 2 <= self.hidden_units <= 32: raise ValueError("hidden_units must be 2..32")
        if self.activation not in ACTIVATIONS: raise ValueError("unsupported activation")
        if len(self.input_weights)!=self.hidden_units or len(self.hidden_bias)!=self.hidden_units or len(self.output_weights)!=self.hidden_units: raise ValueError("gene dimensions mismatch")
        if not .0001 <= self.learning_rate <= .2 or not .01 <= self.mutation_rate <= .8: raise ValueError("gene rate outside safe bounds")
        if any(len(row)!=1 for row in self.input_weights): raise ValueError("only scalar input supported in MVP")
    def to_dict(self): self.validate(); return asdict(self)
    @classmethod
    def from_dict(cls,data):
        g=cls(**data); g.validate(); return g
    def mutated(self,rng):
        d=self.to_dict(); rate=self.mutation_rate
        if rng.random()<rate*.25 and d["hidden_units"]<32:
            d["hidden_units"]+=1; d["input_weights"].append([rng.uniform(-.5,.5)]); d["hidden_bias"].append(rng.uniform(-.2,.2)); d["output_weights"].append(rng.uniform(-.5,.5))
        elif rng.random()<rate*.2 and d["hidden_units"]>2:
            i=rng.randrange(d["hidden_units"]); d["hidden_units"]-=1
            for k in ("input_weights","hidden_bias","output_weights"): d[k].pop(i)
        for row in d["input_weights"]:
            if rng.random()<rate: row[0]+=rng.gauss(0,.25)
        for k in ("hidden_bias","output_weights"): d[k]=[v+rng.gauss(0,.25) if rng.random()<rate else v for v in d[k]]
        if rng.random()<rate: d["output_bias"]+=rng.gauss(0,.2)
        if rng.random()<rate*.2: d["activation"]=rng.choice(ACTIVATIONS)
        if rng.random()<rate: d["learning_rate"]=min(.2,max(.0001,d["learning_rate"]*rng.uniform(.7,1.3)))
        if rng.random()<rate*.2: d["mutation_rate"]=min(.8,max(.01,rate*rng.uniform(.8,1.2)))
        child=Genome.from_dict(d); child.generation=self.generation+1; return child
    @staticmethod
    def crossover(a,b,rng):
        n=min(32,max(2,round((a.hidden_units+b.hidden_units)/2))); rows=[]; biases=[]; outputs=[]
        for i in range(n):
            src=a if i<a.hidden_units and (i>=b.hidden_units or rng.random()<.5) else b; j=i%src.hidden_units
            rows.append([src.input_weights[j][0]]); biases.append(src.hidden_bias[j]); outputs.append(src.output_weights[j])
        g=Genome(n,rng.choice([a.activation,b.activation]),(a.learning_rate+b.learning_rate)/2,(a.mutation_rate+b.mutation_rate)/2,rows,biases,outputs,(a.output_bias+b.output_bias)/2,max(a.generation,b.generation)+1); g.validate(); return g
