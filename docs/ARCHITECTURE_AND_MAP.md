# VENTURA METROPOLITAN — Arquitetura Urbana e Guia Geográfico (39 km × 39 km)

## 1. Convenção Espacial e Compatibilidade com AUTOMOBILISTICA 1

- **Dimensões Totais:** `39.000 m × 39.000 m` (`X ∈ [-19.500, +19.500]`, `Z ∈ [-19.500, +19.500]`) = **1.521 km²**.
- **Origem Compartilhada `(0, 0, 0)`:** Centro do Estreito da Baía de Ventura, exatamente sob a **Ventura Bay Suspension Bridge**.
- **Escala & Eixos:** `1 unidade = 1 metro`, glTF 2.0 right-handed **Y-up** (`+X` Leste, `+Y` Altitude sobre o nível do mar, `-Z` Norte, `+Z` Sul), idêntico aos mapas existentes do AUTOMOBILISTICA 1 (`Sao_Luis`, `Interlagos`, `Monaco`, `Eiger Nordwand`).
- **Grade de Setores:** `10 × 10 = 100 setores` (`Ventura_S00_00` a `Ventura_S09_09`), cada setor medindo **3.900 m × 3.900 m (15,21 km²)** + **21 módulos Hero & Infraestrutura** compartilhando a mesma origem `(0, 0, 0)`.

---

## 2. As Duas Megacidades e as 15 Regiões Temáticas

### Cidade 1 — VENTURA METROPOLIS (Margem Oeste da Baía de Ventura)
1. **Downtown (`downtown`)**: Núcleo metropolitano denso, arranha-céus de 65 m a 340 m (incluindo *Ventura Apex Tower* e passarelas envidraçadas), avenidas com asfalto urbano novo/molhado e postes duplos de 3.028 triângulos.
2. **Financial District (`financial`)**: Torres corporativas de vidro e aço com fachadas cortina recuadas, helipontos, coroas iluminadas em ciano/LED e vista direta para a baía.
3. **Entertainment District (`entertainment`)**: Corredor noturno em néon magenta/ciano, grandes outdoors digitais, casas noturnas, arena e a **Midnight Car Meet Plaza** (com postes quádruplos de 3k triângulos e dezenas de carros estacionados).
4. **Commercial Center (`commercial`)**: Grandes centros comerciais, **Concessionária AUTOMOBILISTICA 1**, oficinas de preparação automotiva, postos 24h *Nitro Fuel* e estacionamentos verticais de 6 andares.
5. **Old Town (`old_town`)**: Bairro histórico em alvenaria de tijolo aparente, pavimentação em paralelepípedo PBR (`cobblestone`), sacadas metálicas, marquises e postes ornamentais quentes (2.980 tris).
6. **Railway District (`railway`)**: Entroncamento ferroviário elevado central, viadutos de concreto, pilares em T e estação principal *Ventura Bayfront Rail Hub*.
7. **University District (`university`)**: Campus moderno da *Ventura Tech University*, bibliotecas, prédios acadêmicos, quadras arborizadas e calçadões iluminados.
8. **Airport District (`airport`)**: Aeroporto Internacional de Ventura — duas pistas paralelas de 3,2 km com balizamento noturno completo, terminal curvo de vidro, torre de controle de 68 m e 8 hangares.
9. **Residential Hills (`residential_hills`)**: Colinas residenciais panorâmicas a noroeste com vilas modernas californianas e o **Ventura Night Observatory Overlook** (mirante icônico sobre as duas megacidades iluminadas).

### Cidade 2 — PACIFIC HEIGHTS (Margem Leste e Costa do Pacífico)
10. **Pacific Heights Core (`pacific_downtown`)**: Segundo grande centro metropolitano com personalidade arquitetônica própria (concreto claro/champanhe, vidro azul-turquesa, torres escalonadas e avenidas largas com palmeiras).
11. **Luxury District (`luxury`)**: Hotéis de alto padrão, condomínios com sacadas reais em balanço, píeres de marina iluminados sobre a baía e paisagismo costeiro.
12. **Harbor District (`harbor`)**: Megaporto de águas profundas com **24 guindastes portuários STS de 48 m**, mais de **1.400 contêineres empilhados**, 4 navios porta-contêineres atracados e torres de iluminação industrial de alta potência.
13. **Industrial District (`industrial`)**: Galpões industriais com telhados dente-de-serra em aço corrugado, contrafortes externos, docas iluminadas, silos cilíndricos e torres de refinaria.
14. **Pacific Coast (`pacific_coast`)**: Rodovia costeira panorâmica de 39 km de extensão ao sul, alamedas de palmeiras da Califórnia, **Santa Ventura Ocean Pier** (480 m mar adentro com roda-gigante/pavilhão iluminado) e **Pacific Point Lighthouse**.
15. **Suburban Area (`suburban`)** & **Mountain Roads (`mountain_roads`)**: Subúrbios residenciais arborizados e a cordilheira norte com **rodovia sinuosa de cânion (touge)**, **4 túneis rodoviários iluminados** com portais esculpidos e florestas densas de pinheiros serranos.

---

## 3. Interligação Rodoviária e Ferroviária Elevada

- **Ventura Bay Suspension Bridge (`Z = +1.950 m`)**: Ponte pênsil monumental de 3,5 km, torres gêmeas de 188 m, cabos parabólicos com colar luminoso noturno, praças de pedágio e pista expressa de 6 faixas.
- **Pacific Harbor Cable-Stayed Bridge (`Z = +7.800 m`)**: Ponte estaiada moderna de 2,9 km com dois pilones em diamante de 165 m e estais metálicos em leque ligando Old Town/Aeroporto ao Porto de Pacific Heights.
- **Northern Bay Expressway Viaduct (`Z = -5.850 m`)**: Viaduto expresso norte conectando Financial District e Residential Hills ao Luxury District.
- **Rede Ferroviária Elevada Contínua (`42,65 km` / 9 Estações)**: Loop duplo elevado sobre pilares de concreto com dormentes, fixações metálicas e trilhos perfil I, servido pelo trem articulado de 6 vagões **Ventura Express** (com animação glTF embutida `VenturaExpress_ElevatedLoop` + `ElevatedTrainController.js`).

---

## 4. Integração Direta no AUTOMOBILISTICA 1 (WebGPU / Three.js)

```javascript
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VenturaWorldStreamer } from './engine/VenturaWorldStreamer.js';
import { ElevatedTrainController } from './engine/ElevatedTrainController.js';
import { VenturaAtmosphere } from './engine/VenturaAtmosphere.js';

let trainCtrl = null;
const atmosphere = new VenturaAtmosphere(THREE, scene, renderer);
atmosphere.applyPreset('ventura_night'); // ou 'rain', 'sunset', 'dawn', 'overcast'

const streamer = new VenturaWorldStreamer({
  scene,
  gltfLoader: new GLTFLoader(),
  manifestUrl: './world_manifest.json',
  loadRadiusMeters: 5800,
  unloadRadiusMeters: 8200,
  onCollisionMeshReady: (mesh, kind, sectorId) => {
    // Conecte ao seu motor de física sem modificar a física dos veículos:
    // kind === 'drivable' (asfalto/pontes/terreno) ou 'building' (paredes/prédios)
  },
  onTrainRootReady: (gltf) => {
    trainCtrl = new ElevatedTrainController(THREE, gltf);
  },
});

await streamer.init();
// No loop do jogo:
streamer.update(playerCar.position.x, playerCar.position.z);
if (trainCtrl) trainCtrl.update(deltaSeconds);
```
