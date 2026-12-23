# Synthetic Table Unit-Alignment Example (example, not dogfood)

Every number below is invented for this fixture. The clean table judges
silent; the drifted table plants one law per column on purpose.

## Clean benchmark table

| Benchmark | Latency | Model size | Accuracy |
|---|---:|---:|---:|
| cs01-retrieval | 120 ms | 512 MB | 84.2% |
| cs02-rerank | 850 ms | 512 MB | 91.5% |

## Drifted table

| Benchmark | Latency | Model size | Accuracy | Tokens |
|---|---:|---:|---:|---:|
| cs03-ocr | 1.2 s | 512 MB | 0.873 | 5 |
| cs04-tts | 900 ms | 1.1 GB | 88.0% | 850 |
| cs05-asr | 2400 ms | 2048 MB | 91.2% | 12345 |
| cs07-vad | 150 ms | 256 MB | 95.0% |

## Block with no delimiter row (advisory A2)

| Benchmark | Latency |
| cs06-tts | 300 ms |
