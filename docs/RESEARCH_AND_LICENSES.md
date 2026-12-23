# Pesquisa de Referências, Modelos 3D, Texturas PBR e Licenças Comerciais

**Projeto:** VENTURA METROPOLITAN — AUTOMOBILISTICA 1 (39 km × 39 km / 1.521 km²)  
**Data da Auditoria:** 2026-12-23  
**Ferramenta Principal:** Blender **5.3.1** (versão estável mais recente oficial `linux-x64`, build 2026-12-08)

---

## 1. Diretriz de Conformidade e Licenciamento

Todos os ativos externos utilizados neste projeto foram auditados quanto a:
1. **Licença Comercial Clara:** Apenas ativos **CC0 1.0 Universal (Domínio Público)** foram incorporados diretamente aos arquivos `.glb`/`.blend` finais.
2. **Originalidade Artística:** Nenhum arquivo, mapa, textura ou modelo proprietário de *Need for Speed (2015)* foi copiado. A estética noturna de Ventura Bay (atmosfera úmida costeira, iluminação sódio/âmbar combinada a néon ciano/magenta, cânions montanhosos ao norte, pontes monumentais e baía urbana) foi usada exclusivamente como direção artística.
3. **Controle de Topologia e UVs:** Todos os modelos externos baixados passam por inspeção de contagem de polígonos, escala métrica (`1 unidade = 1 metro`, Y-up glTF 2.0), UVs e mapas PBR metálico/rugosidade antes de integrarem a biblioteca mestre em Blender 5.3.1.

---

## 2. Auditoria de Fontes Pesquisadas

### 2.1. Poly Haven (https://polyhaven.com/) — **APROVADO (100% CC0 1.0)**
Utilizado como biblioteca principal de **texturas PBR (Albedo, NormalGL, Roughness, AO, Metalness)**, **HDRIs noturnos/crepusculares** e **modelos 3D de vegetação e props industriais**.

| Categoria | Ativos Auditados e Integrados | Licença | Uso em Ventura Metropolitan |
| :--- | :--- | :--- | :--- |
| **Asfalto & Rodovias** | `asphalt_02`, `asphalt_01`, `asphalt_04`, `asphalt_track`, `asphalt_pit_lane` | CC0 1.0 | Asfalto urbano novo/gasto, rodovias expressas, marcas de pneu, remendos |
| **Concreto & Calçadas** | `concrete_floor_worn_001`, `concrete_floor_02`, `concrete_layers_02`, `cracked_concrete_wall`, `pavement_02`, `pavement_03`, `cobblestone_floor_04` | CC0 1.0 | Calçadas, guias/meio-fios, pilares de viaduto/trem elevado, Old Town |
| **Fachadas & Alvenaria** | `concrete_tile_facade`, `exterior_wall_cladding_03`, `rectangular_facade_tiles`, `red_brick_03`, `factory_wall` | CC0 1.0 | Torres corporativas, edifícios residenciais, Old Town e comerciais |
| **Metais & Coberturas** | `corrugated_iron`, `corrugated_iron_02`, `metal_plate`, `rusty_metal_02`, `grey_roof_01` | CC0 1.0 | Galpões industriais, guindastes portuários, pontes, postes e telhados |
| **Terreno & Costa** | `rock_face_03`, `coast_sand_rocks_02`, `leafy_grass`, `aerial_grass_rock` | CC0 1.0 | Encostas de montanha, falésias costeiras, praias e parques urbanos |
| **Modelos 3D Flora & Props** | `jacaranda_tree`, `tree_small_02`, `island_tree_01`, `pine_tree_01`, `fir_tree_01`, `fern_02`, `boulder_01`, `power_box_01`, `Barrel_01`, `covered_car` | CC0 1.0 | Parques, arborização urbana, florestas serranas, zona portuária/industrial |
| **HDRIs Atmosféricos** | `dikhololo_night`, `satara_night`, `kloppenheim_02`, `the_sky_is_on_fire`, `spruit_sunrise`, `canary_wharf` | CC0 1.0 | Iluminação global e reflexos em noites urbanas, pôr do sol, amanhecer e nublado |

### 2.2. AmbientCG (https://ambientcg.com/) — **APROVADO (100% CC0 1.0)**
Utilizado como biblioteca complementar de PBR arquitetônico e rodoviário em alta resolução (`2K JPG` / `NormalGL` / `Roughness` / `Metalness` / `AO`).

| Categoria | Materiais Auditados e Integrados | Licença | Uso em Ventura Metropolitan |
| :--- | :--- | :--- | :--- |
| **Rodovias & Asfalto** | `Asphalt033`, `Asphalt031`, `Road012A`, `Road007` | CC0 1.0 | Variação regional de asfalto (rodovias costeiras, avenidas, áreas residenciais) |
| **Fachadas Arquitetônicas** | `Facade021A`, `Facade022A`, `Facade023A`, `Facade024A` | CC0 1.0 | Detalhamento secundário de fachadas envidraçadas e edifícios corporativos |
| **Concreto, Tijolo & Aço** | `Concrete049`, `Concrete034`, `Bricks108A`, `Metal049A`, `CorrugatedSteel009` | CC0 1.0 | Viadutos ferroviários, túneis, galpões, contêineres e estruturas metálicas |

### 2.3. Sketchfab (https://sketchfab.com/) — **PESQUISADO E AUDITADO (NÃO BAIXADO SEM LICENÇA VERIFICADA)**
Foram consultados via API oficial (`api.sketchfab.com/v3/search?downloadable=true`) modelos de arranha-céus, postes, semáforos, trens elevados, pontes suspensas, palmeiras, hidrantes, galpões e abrigos de ônibus:
- *Low Poly Night City Building Skyline* (6.078 faces) — topologia excessivamente simplificada para padrão AAA.
- *Atlanta Corporate Office Building* (37.290 faces) — licença não retornada/não verificada na API anônima (`license: null`).
- *City Props Collection volume 1* (70.831 faces) / *Classic Street Light Pack* (96.736 faces) — licença comercial não verificável sem autenticação; além disso, excedem ou não seguem o orçamento exato de **~3.000 triângulos por poste** exigido no projeto.
- *Subway Car* (138.684 faces) / *Elevated Mumbai Metro Station* (46.222 faces) — licença não verificada para uso comercial irrestrito.

**Decisão Técnica:** Em estrito cumprimento à diretriz *"Não utilize modelos sem verificar sua licença de utilização comercial"*, nenhum modelo de terceiros do Sketchfab com licença ambígua foi baixado. Todas as estruturas arquitetônicas hero, os **6 modelos de postes de ~3.000 triângulos**, o **sistema ferroviário elevado + trem articulado de 6 vagões**, as **pontes suspensa e estaiada**, os **túneis**, **palmeiras costeiras** e **mobiliário urbano** foram modelados originalmente em **Blender 5.3.1** (100% autorais, limpos para uso comercial no AUTOMOBILISTICA 1).

### 2.4. GitHub (https://github.com/) — **PESQUISADO COMO REFERÊNCIA ARQUITETURAL**
Repositórios analisados:
- `aljanue/Procedural-City-Blender-Addon` — referência de geração procedural em Blender (sem licença explícita no repositório -> não copiado).
- `AbdulSalam-786/DCP-Procedural-City-Blender` — referência de composição urbana em Blender.
- `mintdotgg/free-3d-models` — índice de ativos CC0 GLB.
- `steniojosejose-stack/automobilistica-1-pistas` e `steniojosejose-stack/Auto-1-sao-luis-project` — **repositórios oficiais do AUTOMOBILISTICA 1**, analisados para garantir 100% de compatibilidade de escala (`1 unidade = 1 metro`), eixo (`Y-up glTF 2.0`), origem compartilhada `(0, 0, 0)`, nomenclatura de setores e divisão modular abaixo de **96 MB por arquivo `.glb`** para hospedagem direta no GitHub.
