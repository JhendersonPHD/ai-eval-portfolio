# Dataset leakage near-duplicate clusters

**dataset_leakage_clusterer** -- Jaccard token-similarity clustering over 5 prompts (10 pairs; threshold >= 0.5).

- **verdict: PASS** -- dup_pair_rate 0.200 <= gate 0.200 (2 edges, 2 clusters, worst cluster size 2, 1 isolated)
- max_sim 0.714 | mean_edge_sim 0.657

## Near-duplicate edges (jaccard >= 0.5)

| id_a | id_b | jaccard | union | shared tokens |
|---|---|---|---|---|
| p-1 | p-2 | 0.600 | 5 | quarterly, summarize, the |
| p-3 | p-4 | 0.714 | 7 | quarterly, report, the, to, translate |

## Clusters (connected components, size >= 2)

| cluster | size | members |
|---|---|---|
| cluster-1 | 2 | p-1, p-2 |
| cluster-2 | 2 | p-3, p-4 |

## Isolated prompts

p-5
