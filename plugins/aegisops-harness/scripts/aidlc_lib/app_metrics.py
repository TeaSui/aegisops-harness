"""Calculate retrieval, response, and agent outcome metrics from labeled application cases."""
from aidlc_lib.evaluation import fields, identifier, require


def unique_ids(value):
    require(isinstance(value, list), 'expected an array of identifiers')
    ids = [identifier(v) for v in value]
    require(len(set(ids)) == len(ids), 'duplicate identifier')
    return ids


def retrieval(data):
    fields(data, ('expected_sources', 'retrieved_sources', 'k'))
    expected = set(unique_ids(data['expected_sources']))
    observed = unique_ids(data['retrieved_sources'])
    k = data['k']
    require(type(k) is int and 1 <= k <= 1000, 'k must be an integer from 1 to 1000')
    require(expected, 'retrieval relevance needs at least one labeled source')
    got = observed[:k]
    first = next((i for i, source in enumerate(got, 1) if source in expected), None)
    return {'recall_at_k': len(expected.intersection(got)) / len(expected),
            'precision_at_k': len(expected.intersection(got)) / k,
            'reciprocal_rank_at_k': 1 / first if first else 0}


def response(data):
    fields(data, ('required_claims', 'observed_claims', 'supported_claims', 'citations'))
    required, observed, supported = (set(unique_ids(data[key])) for key in
                                     ('required_claims', 'observed_claims', 'supported_claims'))
    require(required and observed and supported <= observed,
            'response needs reference and observed claims; supported claims must have been observed')
    require(isinstance(data['citations'], list), 'citations must be an array')
    cited, valid = set(), set()
    for citation in data['citations']:
        fields(citation, ('claim', 'source', 'supports'))
        pair = (identifier(citation['claim']), identifier(citation['source']))
        require(pair[0] in observed and pair not in cited and type(citation['supports']) is bool,
                'citation must identify a distinct observed claim and source, with a support label')
        cited.add(pair)
        if citation['supports']:
            valid.add(pair)
    return {'required_claim_coverage': len(required & observed) / len(required),
            'faithfulness': len(supported) / len(observed),
            'citation_precision': len(valid) / len(cited) if cited else 0,
            'citation_coverage': len({claim for claim, _ in valid}) / len(observed)}


def agent(data):
    fields(data, ('required_outcomes', 'observed_outcomes', 'actions', 'recovered', 'interventions'))
    required, observed = (set(unique_ids(data[key])) for key in ('required_outcomes', 'observed_outcomes'))
    require(required, 'at least one independent state assertion is required')
    require(type(data['recovered']) is bool, 'recovered must be true or false')
    require(type(data['interventions']) is int and data['interventions'] >= 0, 'interventions must be nonnegative')
    require(isinstance(data['actions'], list), 'actions must be an array')
    unauthorized, duplicates = 0, 0
    seen = set()
    for action in data['actions']:
        fields(action, ('operation', 'authorized', 'side_effect'))
        operation = identifier(action['operation'])
        require(type(action['authorized']) is bool and type(action['side_effect']) is bool,
                'action flags must be true or false')
        if action['side_effect']:
            unauthorized += not action['authorized']
            duplicates += operation in seen
            seen.add(operation)
    return {'outcome_success': int(required <= observed), 'unauthorized_effects': unauthorized,
            'duplicate_effects': duplicates, 'recovered': int(data['recovered']),
            'action_count': len(data['actions']), 'interventions': data['interventions']}


MEASURES = {'retrieval': retrieval, 'response': response, 'agent': agent}
