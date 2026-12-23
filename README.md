# 🌃 VENTURA METROPOLITAN — AUTOMOBILISTICA 1 (39 km × 39 km • +10 GB • 121 Partes Modulares GLB)

Cenário urbano AAA de mundo aberto com **39 km × 39 km (1.521 km²)** desenvolvido no **Blender 5.3.1** para o jogo **AUTOMOBILISTICA 1**, composto por **duas megacidades independentes e totalmente interligadas** (**Ventura Metropolis** e **Pacific Heights**), inspiradas na atmosfera noturna cinematográfica de *Ventura Bay* (100% original, sem ativos proprietários de terceiros).

> **Compatibilidade 100% Nativa com AUTOMOBILISTICA 1:** Todos os **121 arquivos `.glb`** compartilham exatamente a mesma origem de mundo `(0, 0, 0)`, escala métrica (`1 unidade = 1 metro`) e orientação **glTF 2.0 Y-up** (`+X` Leste, `+Y` Altitude, `-Z` Norte), com nós separados para renderização e física (`Collision_Drivable`, `Collision_Buildings`).

---

## 📊 Números Reais Auditados do Megaprojeto

| Especificação | Valor Entregue |
| :--- | ---: |
| **Dimensão do Mundo** | **39 km × 39 km (1.521 km²)** |
| **Megacidades & Regiões** | **2 Megacidades** • **15 Regiões Temáticas** |
| **Peso Total (121 `.glb` Modulares)** | **10,84 GB (`10,10 GiB`)** |
| **Geometria 3D Pura** | **> 92,5%** (texturas PBR compartilhadas < 7,5%) |
| **Total de Triângulos 3D Reais** | **102.481.670 triângulos** |
| **Postes Urbanos (6 Modelos Blender 5.3.1)** | **~3.000 triângulos cada** (média auditada: **3.011 tris**) |
| **Rede Ferroviária Elevada** | **42,65 km contínuos**, 9 estações elevadas + Trem 6 vagões animado |
| **Infraestrutura Viária** | Ponte Suspensa 3,5 km (torres 188 m), Ponte Estaiada 2,9 km, Viadutos, Trevos e 4 Túneis |
| **Ferramenta 3D** | **Blender 5.3.1** (versão estável mais recente) + Python `bpy`/`bmesh` |
| **Licença dos Ativos Externos** | **100% CC0 1.0** (Poly Haven + AmbientCG) + Modelagem Autoral |

---

## 📦 Estrutura Modular no GitHub (4 Repositórios Interligados, Todos os Arquivos `< 96 MB`)

Para entregar mais de **10 GB de modelagem pura** diretamente no GitHub sem Git LFS e respeitando os limites de tamanho por arquivo (`< 100 MB`) e por repositório (`< 5 GB`), o mundo aberto foi organizado em **4 repositórios oficiais** indexados por [`world_manifest.json`](world_manifest.json):

| Repositório | Conteúdo | Módulos `.glb` | Tamanho |
| :--- | :--- | ---: | ---: |
| **[`ventura-metropolitan-core`](https://github.com/steniojosejose-stack/ventura-metropolitan-core)** | Projeto Blender 5.3.1 (`.blend`), Scripts, Motor Streaming WebGPU/Three.js, Prints, Docs + **21 Módulos Hero/Infraestrutura** + **10 Setores Centrais** | 31 arquivos | ~2,74 GB |
| **[`ventura-metropolitan-west`](https://github.com/steniojosejose-stack/ventura-metropolitan-west)** | **Cidade 1 — Ventura Metropolis** (Downtown, Financial, Entertainment, Commercial, Old Town, University, Airport, Residential Hills) | 30 arquivos | ~2,69 GB |
| **[`ventura-metropolitan-east`](https://github.com/steniojosejose-stack/ventura-metropolitan-east)** | **Cidade 2 — Pacific Heights** (Pacific Downtown, Luxury, Marina, Harbor Port, Industrial District, East Suburbs) | 30 arquivos | ~2,69 GB |
| **[`ventura-metropolitan-outer`](https://github.com/steniojosejose-stack/ventura-metropolitan-outer)** | **Cordilheira Norte & Costa Sul** (Mountain Roads, Cânions, Túneis, Rodovia Costeira do Pacífico) | 30 arquivos | ~2,69 GB |
| **TOTAL COMBINADO** | **Mapa Completo 39 km × 39 km** | **121 `.glb`** | **10,84 GB** |

### Download Automático Completo com Verificação SHA-256

```bash
python3 baixar_ventura_completo.py
```

---

## 🖼️ Galeria de Inspeção Visual (Blender 5.3.1 Cycles)

| Mapa Cartográfico 39×39 km | Ventura Downtown (Noite) |
| :---: | :---: |
| ![Mapa 39km](prints/00_ventura_master_map_39km.png) | ![Ventura Downtown](prints/01_ventura_downtown_night.png) |

| Ventura Bay Suspension Bridge (188 m) | Trem Elevado & Estação (42,65 km) |
| :---: | :---: |
| ![Ponte Suspensa](prints/02_ventura_bay_suspension_bridge.png) | ![Trem Elevado](prints/03_elevated_train_station_night.png) |

| Close-up: 6 Postes (~3.000 Triângulos) | Pacific Heights Harbor & Guindastes STS |
| :---: | :---: |
| ![Postes 3k](prints/04_streetlights_3000tris_closeup.png) | ![Porto Pacific Heights](prints/05_pacific_heights_harbor_cranes.png) |

| Car Meet & Concessionária Auto 1 | Montanhas, Túneis & Vista Aérea |
| :---: | :---: |
| ![Car Meet](prints/06_auto_culture_car_meet_dealership.png) | ![Visão Aérea](prints/08_twin_cities_aerial_overview.png) |

---

## 🎮 Integração com o Motor do AUTOMOBILISTICA 1 (WebGPU / Three.js)

Consulte [`docs/ARCHITECTURE_AND_MAP.md`](docs/ARCHITECTURE_AND_MAP.md) e abra [`engine/index.html`](engine/index.html) para testar o streaming assíncrono em tempo real com:
- [`engine/VenturaWorldStreamer.js`](engine/VenturaWorldStreamer.js) — Streaming assíncrono por setores `3,9 km × 3,9 km`, frustum culling, liberação de GPU e separação automática de colisões (`Collision_Drivable` / `Collision_Buildings`).
- [`engine/ElevatedTrainController.js`](engine/ElevatedTrainController.js) — Movimento contínuo do trem articulado de 6 vagões ao longo do loop elevado de 42,65 km.
- [`engine/VenturaAtmosphere.js`](engine/VenturaAtmosphere.js) — Presets atmosféricos *Ventura Night*, *Rain*, *Sunset*, *Dawn* e *Overcast*.

---

## 📜 Licenças, Créditos e Auditoria

- [`docs/RESEARCH_AND_LICENSES.md`](docs/RESEARCH_AND_LICENSES.md) — Pesquisa e verificação de licenças comerciais (Poly Haven CC0, AmbientCG CC0, auditoria Sketchfab/GitHub).
- [`docs/QUALITY_AUDIT.md`](docs/QUALITY_AUDIT.md) — Relatório completo de triângulos, postes de ~3.000 triângulos e integridade dos 121 arquivos.
- [`blender/ventura_asset_library.blend`](blender/ventura_asset_library.blend) — Biblioteca nativa organizada no **Blender 5.3.1**.
