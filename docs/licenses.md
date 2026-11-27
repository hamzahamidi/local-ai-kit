# License matrix

The matrix covers the starter profile and candidate engines and model artifacts. The starter uses MLX, MLX VLM, MLX Audio and Qwen 3.5 9B. Consult the artifact links in the [model catalog](models.md) for source terms.

| Capability | Engine | Model artifact | Current terms | Personal and indie use | Employer use |
| --- | --- | --- | --- | --- | --- |
| Language and vision | MLX VLM 0.8.1, MIT | Qwen3.5 9B and Qwen3.8 27B MLX conversions, Apache 2.0 | Include required license and copyright notices when redistributing. No model account or revenue threshold is stated in the reviewed cards. | Permitted by the stated licenses, subject to their notice terms. | The model licenses permit commercial use. Employer data handling and workplace policy remain separate. Do not send employer code to hosted agents without authorization. |
| Image generation and editing | MFLUX 0.24.0, MIT | FLUX.2 Klein 4B upstream and Runpod MFLUX 4 bit conversion, Apache 2.0 | The conversion card identifies the BFL upstream and Apache 2.0 terms. No registration or revenue threshold is stated. | Permitted by the stated licenses, subject to their notice terms. | The model license permits commercial use. Employer data handling and workplace policy remain separate. |
| Speech recognition | whisper.cpp 1.9.5, MIT | ggerganov whisper.cpp Q5 conversion, MIT | The selected model file is from the MIT tagged repository. No registration or revenue threshold is stated. | Permitted by the stated licenses, subject to their notice terms. | The model license permits commercial use. Keep recordings and transcripts within employer policy. |
| Voice generation | MLX Audio 0.6.8, MIT | VoxCPM2 upstream and MLX conversion, Apache 2.0 | The upstream model card states Apache 2.0. Use reference voices only with authorization. | Permitted by the stated licenses, subject to their notice terms. | The model license permits commercial use. Voice sample rights and employer data handling remain separate. |
| Background removal | rembg 2.0.88, MIT | BiRefNet and the selected ONNX conversion, MIT | The runtime default is BRIA RMBG 2.0, whose card requires a paid commercial agreement. This plan explicitly selects BiRefNet and excludes the default. | BiRefNet is listed as MIT. | BiRefNet is listed as MIT. Employer data handling remains separate. |

## Engine and model distinction

An engine license does not replace a model license. The registry records both the runtime and the exact downloaded conversion. Upstream model pages and conversion cards are linked from [docs/models.md](models.md).

## Deferred licensing

* Stable Audio 3 Small SFX is excluded from P0. Its current Stability terms, registration conditions, revenue threshold, affiliate definition, and auxiliary component terms require a separate review and explicit approval before download or use.
* ACE Step 1.5 is not in the current P0 manifest. Review the engine and every required model component before a later music approval.
* Wan 2.2, LTX, FLUX 3, Krea, and other experimental models are deferred. No license acceptance or account registration is authorized by this report.
