"""Exact causal assistant-only loss with output projection restricted to supervised positions."""
import torch
import torch.nn.functional as F

def selective_loss(model, inputs, num_items_in_batch=None, return_outputs=False):
    labels=inputs['labels']
    assert labels.ndim==2 and labels.shape[0]==1 and labels[0,0].item()==-100
    # Logit at position t predicts label at position t+1, including EOS.
    shifted=labels[0,1:]
    positions=torch.nonzero(shifted.ne(-100),as_tuple=True)[0]
    targets=shifted.index_select(0,positions)
    assert targets.numel()>0
    kwargs={k:v for k,v in inputs.items() if k!='labels'}
    outputs=model(**kwargs,logits_to_keep=positions,use_cache=False)
    logits=outputs.logits
    assert logits.ndim==3 and logits.shape[:2]==(1,targets.numel()),('selective logits shape',logits.shape,targets.shape)
    if num_items_in_batch is None:
        loss=F.cross_entropy(logits[0].float(),targets,reduction='mean')
    else:
        loss=F.cross_entropy(logits[0].float(),targets,reduction='sum')/num_items_in_batch
    return (loss,outputs) if return_outputs else loss
