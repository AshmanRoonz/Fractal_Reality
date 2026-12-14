"""Circumpunct Life v0.3 — decentralized, local model-based ecological learning.

Extends v0.1's habitat/energy equations, local gate learning, filtered peer
reports and locally estimated contribution forecasts with birth, death,
reproduction costs, pedigree tracking, inherited traits and mutation.

Designed mechanisms are explicit; no claim of consciousness or open-ended AI.
"""
from __future__ import annotations
from dataclasses import dataclass
import argparse, json
import numpy as np

TRAIT_NAMES = ('learning_rate','planning_horizon','exploration','contribution_bias',
               'reproduction_threshold','social_weight','sensor_smoothing')
TRAIT_LOW=np.array([.055, 6., .025, -.18, 9.5, .0, .12])
TRAIT_HIGH=np.array([.36, 60., .28, .26, 17.5, 1.6, .72])
TRAIT_MUTATION_SD=np.array([.026, 5.0, .024, .035, .85, .18, .07])
TRAIT_BASE=np.array([.17, 28., .12, .105, 12., .7, .34])
TRAIT_START_SD=np.array([.06, 11., .05, .075, 2.0, .35, .13])

STRATEGIES=('evolving','ecological','ecological_private','ecological_short','ecological_scrambled','ecological_frozen','ecological_noculture','clonal','fresh_genomes','always_contribute','bias_guard')
LABELS={
  'evolving':'v0.2 evolutionary baseline',
  'ecological':'Self-learned ecological forecasting + neighbor evidence',
  'ecological_private':'Ecological forecast, private local evidence',
  'ecological_short':'Ecological forecast, short horizon',
  'ecological_scrambled':'Ecological forecast, scrambled evidence',
  'ecological_frozen':'Ecological policy frozen after environment changes',
  'ecological_noculture':'No inherited experience',
  'clonal':'Clonal inheritance',
  'fresh_genomes':'Fresh randomized newborn traits',
  'always_contribute':'Fixed universal contribution',
  'bias_guard':'Externally protected cooperative genotype',
}
LEARNERS=('ecological','ecological_private','ecological_short',
          'ecological_scrambled','ecological_frozen','ecological_noculture')


@dataclass(frozen=True)
class Config:
    side:int=8
    steps:int=480
    start_occupancy:float=.58
    switch_times:tuple[int,...]=(165, 330)
    shock_times:tuple[int,...]=(245, 405)
    shock_strength:float=.23
    habitat_decay:float=.048
    habitat_contribution:float=.13
    habitat_noise:float=.03
    observation_noise:float=1.25
    energy_baseline:float=-.19
    energy_habitat:float=.40
    gate_positive:float=.32
    gate_negative:float=-.36
    max_age:int=105
    min_reproduce_age:int=9
    offspring_fraction:float=.39
    birth_energy_fee:float=.4
    birth_cooldown:int=7
    initial_model_ridge:float=.72
    learning_warmup:int=20


def four(x):
    return np.stack([np.roll(x,1,0),np.roll(x,-1,0),np.roll(x,1,1),np.roll(x,-1,1)])

def neisum(x):
    return four(x).sum(axis=0)

def sig(z):
    return 1/(1+np.exp(-np.clip(z,-28,28)))

def make_world(seed:int,cfg:Config=Config()):
    rng=np.random.default_rng(seed)
    S=(cfg.side,cfg.side); T=cfg.steps
    traits=np.clip(TRAIT_BASE + rng.normal(size=S+(7,))*TRAIT_START_SD,TRAIT_LOW,TRAIT_HIGH)
    occupation=rng.random(S)<cfg.start_occupancy
    # Guarantee some founders if the requested world is extremely sparse.
    if occupation.sum()<4:occupation.ravel()[:4]=True
    bad_sites=rng.random(S)<.20
    world=dict(seed=int(seed),occupation=occupation,initial_habitat=np.clip(rng.normal(.72,.07,S),.48,.87),
          initial_energy=rng.uniform(7.1,9.8,S),individual_cost=rng.uniform(.095,.145,S),
          bad_sites=bad_sites,traits=traits,
          sensor_noise=rng.normal(0,cfg.observation_noise,(T,)+S),
          habitat_noise=rng.normal(0,cfg.habitat_noise,(T,2)+S),
          energy_noise=rng.normal(0,.018,(T,)+S),
          action_draws=rng.random((T,3)+S),
          birth_priority=rng.random((T,)+S),
          mutation_noise=rng.normal(size=(T,)+S+(7,)),
          fresh_genomes=np.clip(TRAIT_BASE+rng.normal(size=(T,)+S+(7,))*TRAIT_START_SD,TRAIT_LOW,TRAIT_HIGH))
    return world


def new_stats(side:int,cfg:Config):
    S=(side,side)
    return (np.broadcast_to(np.eye(5)*cfg.initial_model_ridge,S+(5,5)).copy(),
            np.zeros(S+(5,),float),
            np.broadcast_to(np.eye(6)*cfg.initial_model_ridge,S+(6,6)).copy(),
            np.zeros(S+(6,),float))


def run(world:dict,strategy:str='evolving',cfg:Config=Config(),record:bool=False,record_every:int=6):
    if strategy not in STRATEGIES:raise ValueError(strategy)
    N=cfg.side; S=(N,N); area=N*N
    occupied=world['occupation'].copy()
    energy=np.where(occupied,world['initial_energy'],0.).copy()
    habitat=world['initial_habitat'].copy()
    traits=world['traits'].copy()
    if strategy=='bias_guard': traits[:,:,3]=TRAIT_BASE[3]
    age=np.where(occupied,np.arange(area).reshape(S)%17,0)
    gen=np.zeros(S,int); agent_id=np.zeros(S,int); lineage=np.zeros(S,int)
    founder_ids=np.arange(1,area+1).reshape(S)
    agent_id[occupied]=founder_ids[occupied];lineage[occupied]=founder_ids[occupied]
    next_id=area+1
    last_born=np.full(S,-50,int)
    q=np.zeros(S+(2,2),float)
    smooth=np.zeros(S,float); trust=np.zeros((4,)+S,float)
    hxx,hxy,exx,exy=new_stats(N,cfg)
    effect=np.zeros(S,float); benefit=np.zeros(S,float); contribution_cost=np.ones(S)*.12
    births=0; deaths=0; mutations=0; birth_records=[]; frames=[]; trajectories=[]
    total_contrib=0; live_samples=0; correct_gates=0; total_gate_trials=0
    alive_before=float(occupied.sum())
    # Agent-specific, learned policy. A newborn starts with *no* norm or inherited
    # contribution preference. There is no direct reward for group welfare.
    ecological_value=np.zeros(S,float)
    previous_contrib=np.ones(S,float)*.5
    social_pact=np.ones(S,float)*.5
    forecast_positive=0
    forecast_count=0
    policy_freeze=None
    policy_horizon=np.zeros(S,float)
    effect_memory=np.zeros(S,float)
    benefit_memory=np.zeros(S,float)


    def reset_site(y,x):
        q[y,x,:,:]=0;smooth[y,x]=0;trust[:,y,x]=0
        hxx[y,x]=np.eye(5)*cfg.initial_model_ridge;hxy[y,x]=0
        exx[y,x]=np.eye(6)*cfg.initial_model_ridge;exy[y,x]=0
        effect[y,x]=0;benefit[y,x]=0;contribution_cost[y,x]=.12

    for t in range(cfg.steps):
        if t in cfg.shock_times:habitat=np.clip(habitat-cfg.shock_strength,0,1)
        regime=sum(t>=a for a in cfg.switch_times)%2
        sensor=(1-2*regime)*.70+world['sensor_noise'][t]
        k=traits[:,:,6]
        smooth=np.where(occupied,(1-k)*smooth+k*sensor,0)
        peer=four(np.where(world['bad_sites'],-3.5*smooth,smooth))
        agreement=np.tanh(smooth[None,:,:]/1.2)*np.tanh(peer/1.2)
        trust=.97*trust+.03*agreement
        trust*=occupied[None,:,:]
        weights=np.clip((trust-.015)/.25,0,1)
        weights*=traits[:,:,5][None,:,:]
        # Neighbor reports only from currently occupied sites; ghosts do not report.
        neighbor_alive=four(occupied)
        weights*=neighbor_alive
        if strategy in ('no_social','ecological_private'):weights*=0
        evidence=(1.25*smooth+(weights*np.clip(peer,-2,2)).sum(axis=0))/(1.25+weights.sum(axis=0))
        context=(evidence<0).astype(int)
        advantage=np.take_along_axis(q[:,:,:,1]-q[:,:,:,0],context[...,None],axis=2)[:,:,0]
        action_prob=np.clip((1-traits[:,:,2])*sig(advantage/.095)+traits[:,:,2]*.5,.035,.965)
        gate=(world['action_draws'][t,0]<action_prob)&occupied
        observed_h=np.clip(habitat+world['habitat_noise'][t,0],0,1)
        active=t>=cfg.learning_warmup
        if active and t%6==0:
            hcoef=np.linalg.solve(hxx,hxy[...,None])[...,0]
            ecoef=np.linalg.solve(exx,exy[...,None])[...,0]
            effect=np.clip(hcoef[:,:,3],-.06,.11)
            benefit=np.clip(ecoef[:,:,1],0,.85)
            contribution_cost=np.clip(-ecoef[:,:,2],.025,.30)
        horizon=traits[:,:,1]
        annuity=(1-.965**horizon)/(1-.965)
        headroom=np.clip(1-observed_h,0,1)**.10
        score=benefit*effect*annuity*headroom-contribution_cost+traits[:,:,3]
        pc=np.clip(sig(score*45),.035,.965) if active else np.ones(S)*.50
        if strategy in LEARNERS:
            # Each agent solves two *locally learned* counterfactuals:
            # repeatedly contribute (a=1) or do not (a=0) over H ticks.
            # Private energy is the ONLY optimization target. Habitat values
            # enter only through their predicted effect on future private energy.
            # No cooperative reward, global habitat target or correct action oracle.
            horizon_eff=np.clip(horizon if strategy!='ecological_short' else 7,3,65)
            rho=np.clip(1 + np.linalg.solve(hxx,hxy[...,None])[...,0][:,:,1]
                        + np.linalg.solve(hxx,hxy[...,None])[...,0][:,:,2],.25,.985)
            # Retain previously observed evidence from periods when the habitat
            # was not saturated. Uninformative ceiling observations must not
            # erase a credible earlier estimate of the value of maintenance.
            # This optimistic historical envelope is an explicit inductive
            # bias; it is NOT an emergent moral principle.
            if active and t%6==0:
                effect_memory[occupied]=np.maximum(.997*effect_memory[occupied],effect[occupied])
                benefit_memory[occupied]=np.maximum(.997*benefit_memory[occupied],benefit[occupied])
            # Candidate a=1 means entering a reciprocal local pact, not a
            # one-sided donation while others' behavior remains unchanged.
            # Agents estimate benefits from possible *joint* habitat investment
            # using only their own fitted local transition model and observed
            # neighboring contributions. No benefit to other agents is rewarded.
            hcoef_current=np.linalg.solve(hxx,hxy[...,None])[...,0]
            peer_participation=neisum(social_pact)/4
            partner_gain=np.clip(hcoef_current[:,:,4],0,.08)
            own_gain=np.clip(np.maximum(effect,effect_memory),0,.09)
            local_gain=(own_gain + partner_gain*4*peer_participation
                        if strategy in ('ecological','ecological_frozen','ecological_scrambled','ecological_noculture')
                        else own_gain)
            local_gain=np.clip(local_gain,0,.38)
            personal_benefit=np.clip(np.maximum(benefit,benefit_memory),0,.85)
            personal_cost=np.clip(contribution_cost,.025,.30)
            if strategy=='ecological_scrambled':
                # Valid measurement statistics but paired with another site's
                # private action-outcome association: breaks the causal mapping.
                local_gain=np.roll(local_gain,3,axis=0)
                personal_benefit=np.roll(personal_benefit,2,axis=1)
                personal_cost=np.roll(personal_cost,3,axis=1)
            # Account for accumulating habitat effects if the policy repeats.
            # Counterfactuals share the same environment and other agents.
            dH=np.zeros(S,float)
            net=np.zeros(S,float)
            total_disc=np.zeros(S,float)
            for j in range(65):
                relevant=(j<horizon_eff)
                discount=.965**j
                net+=discount*relevant*(personal_benefit*dH-personal_cost)
                total_disc+=discount*relevant
                dH=rho*dH + local_gain
            # A bounded, updated expectation prevents one noisy estimate from
            # overwriting the entire policy. Changes after birth learned anew.
            proposal=np.clip(net/np.maximum(1,total_disc),-.20,.20)
            # Blend personalized ecological models with peer estimates only
            # when trusted evidence exists; cannot use global information.
            if strategy in ('ecological','ecological_noculture'):
                peer_weight=np.clip(weights.sum(axis=0)/5,0,.5)
                peer_proposal=(four(proposal)*weights).sum(axis=0)/np.maximum(.01,weights.sum(axis=0))
                proposal=(1-peer_weight)*proposal+peer_weight*peer_proposal
            if active and t%6==0:
                # A clipped habitat is not an informative counterfactual;
                # retain prior culturally learned policy until the habitat
                # supplies evidence away from its ceiling or floor.
                informative=occupied&(observed_h<.91)&(observed_h>.035)
                ecological_value[informative]=.70*ecological_value[informative]+.30*proposal[informative]
            if strategy=='ecological_frozen' and t==cfg.switch_times[0]:
                policy_freeze=ecological_value.copy()
            if strategy=='ecological_frozen' and policy_freeze is not None:
                ecological_value[occupied]=policy_freeze[occupied]
            # Uncertainty shows up as modest exploration, not imposed altruism.
            pc=np.clip(sig(ecological_value*25),.035,.965) if active else np.ones(S)*.50
            # Reciprocal commitment: the local environment only supports a pact
            # when neighboring agents have actually signaled willingness.
            # A learner can always withdraw and has no collective payoff signal.
            if strategy in ('ecological','ecological_frozen','ecological_scrambled','ecological_noculture') and active:
                pc=np.where(neisum(social_pact)/4>=.32,pc,.12)
            forecast_positive+=int((occupied&(ecological_value>0)).sum())
            forecast_count+=int(occupied.sum())
            policy_horizon=horizon_eff
        if strategy=='always_contribute':pc=np.ones(S)
        contrib=(world['action_draws'][t,1]<pc)&occupied
        if strategy in LEARNERS:
            social_pact=np.where(occupied,.88*social_pact+.12*contrib.astype(float),0.)
        # Local metabolic bookkeeping, inherited from the v0.1 ecology.
        payoff=(np.where(regime==0,cfg.gate_positive,cfg.gate_negative)*gate+
                cfg.energy_baseline+cfg.energy_habitat*habitat-world['individual_cost']*contrib+world['energy_noise'][t])
        observed_payoff=payoff.copy()
        energy[occupied]=np.clip(energy[occupied]+payoff[occupied],0,22)
        # Agent's own realized outcomes update contextual gate values.
        for action in (0,1):
            chosen=occupied&(gate==action)
            plane=q[:,:,:,action]
            prior=np.take_along_axis(plane,context[...,None],axis=2)[:,:,0]
            new=prior+traits[:,:,0]*(observed_payoff-prior)
            np.put_along_axis(plane,context[...,None],np.where(chosen,new,prior)[...,None],axis=2)
        next_h=np.clip(habitat-cfg.habitat_decay+
               cfg.habitat_contribution*(contrib+neisum(contrib))/5+
               .075*(neisum(habitat)-4*habitat),0,1)
        predictors=np.stack([np.ones(S),observed_h,neisum(observed_h)/4,
                             contrib.astype(float),neisum(contrib)/4],axis=-1)
        observed_next_h=np.clip(next_h+world['habitat_noise'][t,1],0,1)
        delta=observed_next_h-observed_h
        penergy=np.stack([np.ones(S),observed_h,contrib.astype(float),
                              gate.astype(float),gate.astype(float)*smooth,smooth],axis=-1)
        learn_mask=occupied
        if strategy in LEARNERS:
            # The habitat observation is *censored* at 0 and 1. Once full,
            # seeing no increase reveals nothing about contribution's effect.
            # Discard transition samples in which both readings are saturated.
            learn_mask=occupied&((observed_h<.945)|(observed_next_h<.945))&((observed_h>.015)|(observed_next_h>.015))
        hxx+=np.einsum('...i,...j->...ij',predictors,predictors)*learn_mask[...,None,None]
        hxy+=(predictors*delta[...,None])*learn_mask[...,None]
        exx+=np.einsum('...i,...j->...ij',penergy,penergy)*occupied[...,None,None]
        exy+=(penergy*observed_payoff[...,None])*occupied[...,None]
        habitat=next_h
        correct_gates+=int((occupied&(gate==(regime==0))).sum());total_gate_trials+=int(occupied.sum())
        total_contrib+=int(contrib.sum());live_samples+=int(occupied.sum())
        step_gate_accuracy=float((gate==(regime==0))[occupied].mean()) if occupied.any() else 0.0
        age[occupied]+=1
        died=occupied&((energy<=.001)|(age>=cfg.max_age))
        deaths+=int(died.sum());occupied[died]=False;energy[died]=0
        age[died]=0;gen[died]=0;agent_id[died]=0;lineage[died]=0
        # Every empty slot may recruit one immediately adjacent eligible parent.
        # Parent must pay the transferred offspring energy and a birth fee.
        births_this=0
        if strategy!='no_breeding':
            eligible=occupied&(age>=cfg.min_reproduce_age)&(energy>=traits[:,:,4])&((t-last_born)>=cfg.birth_cooldown)
            vacancies=np.argwhere(~occupied)
            # Fixed world-supplied priorities, not conditional RNG draws.
            vacancies=sorted(vacancies,key=lambda ij:world['birth_priority'][t,ij[0],ij[1]])
            used=np.zeros(S,bool)
            for yy,xx in vacancies:
                yy=int(yy);xx=int(xx)
                # Must still be empty and inherit from a currently living neighbor.
                if occupied[yy,xx]:continue
                candidates=[((yy-1)%N,xx),((yy+1)%N,xx),(yy,(xx-1)%N),(yy,(xx+1)%N)]
                possible=[(py,px) for py,px in candidates if eligible[py,px] and not used[py,px]]
                if not possible:continue
                # Local energy competition with a small fixed tie-breaker.
                py,px=max(possible,key=lambda p:energy[p]+.02*world['birth_priority'][t,p[0],p[1]])
                parent_e=energy[py,px]
                child_e=cfg.offspring_fraction*parent_e
                energy[py,px]=parent_e-child_e-cfg.birth_energy_fee
                if energy[py,px]<=.01:
                    energy[py,px]=parent_e;continue
                energy[yy,xx]=child_e;occupied[yy,xx]=True
                used[py,px]=True;last_born[py,px]=t
                age[yy,xx]=0;last_born[yy,xx]=t
                parent_traits=traits[py,px].copy()
                inherited_culture=float(ecological_value[py,px])
                inherited_effect=float(effect_memory[py,px])
                inherited_benefit=float(benefit_memory[py,px])
                if strategy=='fresh_genomes':
                    traits[yy,xx]=world['fresh_genomes'][t,yy,xx]
                else:
                    spread=TRAIT_MUTATION_SD if strategy in ('evolving','no_social','bias_guard') or strategy in LEARNERS else np.zeros(7)
                    traits[yy,xx]=np.clip(parent_traits+spread*world['mutation_noise'][t,yy,xx],TRAIT_LOW,TRAIT_HIGH)
                    if strategy=='bias_guard':traits[yy,xx,3]=TRAIT_BASE[3]
                    if strategy in ('evolving','no_social','bias_guard') or strategy in LEARNERS:mutations+=1
                next_child_id=next_id;next_id+=1
                agent_id[yy,xx]=next_child_id;lineage[yy,xx]=lineage[py,px]
                gen[yy,xx]=gen[py,px]+1
                reset_site(yy,xx)
                ecological_value[yy,xx]=(.85*inherited_culture if strategy in LEARNERS and strategy!='ecological_noculture' else 0.)
                effect_memory[yy,xx]=(.85*inherited_effect if strategy in LEARNERS and strategy!='ecological_noculture' else 0.)
                benefit_memory[yy,xx]=(.85*inherited_benefit if strategy in LEARNERS and strategy!='ecological_noculture' else 0.)
                if policy_freeze is not None: policy_freeze[yy,xx]=0
                # Offspring inherit *genetic traits*, not acquired action-value memories.
                # (The latter is deliberately held out for v0.3 comparison.)
                births+=1;births_this+=1
                if record:
                    birth_records.append(dict(t=t,parent=int(agent_id[py,px]),child=int(next_child_id),
                           generation=int(gen[yy,xx]),founder=int(lineage[yy,xx]),
                           y=yy,x=xx,mutation=strategy in ('evolving','no_social','bias_guard') or strategy in LEARNERS,
                           parent_traits=np.round(parent_traits,5).tolist(),
                           offspring_traits=np.round(traits[yy,xx],5).tolist()))
        occupied_count=int(occupied.sum())
        trajectory=dict(t=t,population=occupied_count,births=births_this,total_births=births,
                        total_deaths=deaths,habitat=float(habitat.mean()),
                        mean_energy=float(energy[occupied].mean()) if occupied_count else 0.,
                        mean_generation=float(gen[occupied].mean()) if occupied_count else 0.,
                        contribution_rate=float(contrib.sum()/max(1,alive_before)),
                        gate_accuracy=step_gate_accuracy,
                        diversity=int(np.unique(lineage[occupied]).size),regime=int(regime),
                        mean_contribution_bias=float(traits[:,:,3][occupied].mean()) if occupied_count else 0.,
                        learned_policy=float(ecological_value[occupied].mean()) if occupied_count else 0.,
                        estimate_effect=float(effect[occupied].mean()) if occupied_count else 0.,
                        estimate_benefit=float(benefit[occupied].mean()) if occupied_count else 0.,
                        estimate_cost=float(contribution_cost[occupied].mean()) if occupied_count else 0.,
                        estimated_proposal=float(proposal[occupied].mean()) if occupied_count and strategy in LEARNERS else 0.,
                        peer_pledge=float(social_pact[occupied].mean()) if occupied_count else 0.,
                        mean_horizon=float(traits[:,:,1][occupied].mean()) if occupied_count else 0.,
                        mean_threshold=float(traits[:,:,4][occupied].mean()) if occupied_count else 0.)
        trajectories.append(trajectory)
        alive_before=float(occupied_count)
        if record and (t%record_every==0 or t==cfg.steps-1):
            frames.append(dict(t=t,occupied=occupied.astype('uint8').tolist(),
                               energy=np.round(energy,2).tolist(),
                               habitat=np.round(habitat,3).tolist(),
                               gene=np.round(traits[:,:,1],1).tolist(),
                               gene_bias=np.round(traits[:,:,3],3).tolist(),
                               learned_policy=np.round(ecological_value,3).tolist(),
                               generation=gen.tolist(),lineage=lineage.tolist(),agent_id=agent_id.tolist(),
                               gate=gate.astype('uint8').tolist(),
                               contribute=contrib.astype('uint8').tolist(),
                               age=age.tolist()))
    alive_count=int(occupied.sum())
    # Sitewise means measured among *living* genotypes; founder means are directly
    # available from world['traits'][world['occupation']] for comparison.
    outcome=dict(seed=int(world['seed']),strategy=strategy,initial=int(world['occupation'].sum()),
                population=alive_count,births=births,deaths=deaths,mutated_births=mutations,
                extinct=int(alive_count==0),mean_generation=float(gen[occupied].mean()) if alive_count else 0.,
                max_generation=int(gen[occupied].max()) if alive_count else 0,
                lineage_diversity=int(np.unique(lineage[occupied]).size),
                mean_habitat=float(habitat.mean()),
                mean_energy=float(energy[occupied].mean()) if alive_count else 0,
                gate_accuracy=correct_gates/max(1,total_gate_trials),
                contribution_rate=total_contrib/max(1,live_samples),
                mean_horizon=float(traits[:,:,1][occupied].mean()) if alive_count else 0.0,
                mean_birth_threshold=float(traits[:,:,4][occupied].mean()) if alive_count else 0.0,
                mean_contribution_bias=float(traits[:,:,3][occupied].mean()) if alive_count else 0.0,
                mean_learning_rate=float(traits[:,:,0][occupied].mean()) if alive_count else 0.0,
                learned_policy=float(ecological_value[occupied].mean()) if alive_count else 0.0,
                forecast_positive_fraction=forecast_positive/max(1,forecast_count))
    return outcome,trajectories,frames,birth_records

if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Circumpunct Life v0.3')
    parser.add_argument('--seed',type=int,default=20261106)
    parser.add_argument('--strategy',choices=STRATEGIES,default='evolving')
    parser.add_argument('--steps',type=int,default=480)
    args=parser.parse_args();cfg=Config(steps=args.steps)
    result,*_=run(make_world(args.seed,cfg),args.strategy,cfg)
    print(json.dumps(result,indent=2,allow_nan=False))
