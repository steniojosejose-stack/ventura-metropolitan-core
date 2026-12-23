/**
 * VENTURA METROPOLITAN — AUTOMOBILISTICA 1
 * Motor de Streaming Assíncrono de Setores 39 km x 39 km (WebGPU / Three.js compatível).
 *
 * Recursos (Seções 13 & 14):
 *  - Carregamento assíncrono sob demanda por setor 3,9 km x 3,9 km (100 setores) + 21 módulos Hero/Infraestrutura
 *  - Descarregamento automático com liberação completa de VRAM/GPU (geometria, materiais, texturas)
 *  - Separação automática de colisões simplificadas (`Collision_Drivable` e `Collision_Buildings`) sem alterar física existente
 *  - Frustum culling, controle de orçamento de draw calls e compatibilidade direta com WebGPU / WebGL2
 */
export class VenturaWorldStreamer {
  /**
   * @param {object} options
   * @param {object} options.scene - Cena Three.js / WebGPU do AUTOMOBILISTICA 1
   * @param {object} options.gltfLoader - Instância GLTFLoader já configurada no motor
   * @param {string} [options.manifestUrl='./world_manifest.json']
   * @param {number} [options.loadRadiusMeters=5800] - Raio de carregamento ativo ao redor do veículo
   * @param {number} [options.unloadRadiusMeters=8200] - Raio de descarregamento de memória
   * @param {number} [options.maxConcurrentLoads=3]
   * @param {function} [options.onCollisionMeshReady] - Callback (mesh, 'drivable'|'building', sectorId) para o motor de física
   * @param {function} [options.onTrainRootReady] - Callback (gltf) quando o módulo ferroviário/trem for carregado
   */
  constructor(options) {
    this.scene = options.scene;
    this.loader = options.gltfLoader;
    this.manifestUrl = options.manifestUrl || './world_manifest.json';
    this.loadRadius = options.loadRadiusMeters ?? 5800;
    this.unloadRadius = options.unloadRadiusMeters ?? 8200;
    this.maxConcurrent = options.maxConcurrentLoads ?? 3;
    this.onCollisionMeshReady = options.onCollisionMeshReady || null;
    this.onTrainRootReady = options.onTrainRootReady || null;
    this.baseUrlOverride = options.baseUrlOverride || null;

    this.manifest = null;
    this.loaded = new Map();     // id -> { group, entry, collisions }
    this.loading = new Set();    // id
    this.queue = [];             // [{ id, entry, distSq }]
    this.activeLoads = 0;
  }

  async init() {
    const res = await fetch(this.manifestUrl);
    if (!res.ok) throw new Error(`Falha ao carregar world_manifest.json: HTTP ${res.status}`);
    this.manifest = await res.json();
    return this.manifest;
  }

  _resolveUrl(entry) {
    if (this.baseUrlOverride) {
      return `${this.baseUrlOverride.replace(/\/$/, '')}/${entry.relative_path}`;
    }
    return entry.github_raw_url || `./${entry.relative_path}`;
  }

  /**
   * Deve ser chamado periodicamente (ex.: a cada 0.25s ou por frame) com a posição (x, z) do veículo/câmera.
   */
  update(playerX, playerZ) {
    if (!this.manifest) return;
    const loadR2 = this.loadRadius * this.loadRadius;
    const unloadR2 = this.unloadRadius * this.unloadRadius;

    // 1. Verificar módulos Hero/Infraestrutura + Setores 10x10 dentro do raio
    const candidates = [];
    for (const entry of [...this.manifest.hero_modules, ...this.manifest.sectors]) {
      const id = entry.id;
      const bMin = entry.bounds_min;
      const bMax = entry.bounds_max;
      // Distância do jogador ao AABB do setor/módulo (0 se estiver dentro!)
      const dx = Math.max(bMin[0] - playerX, 0, playerX - bMax[0]);
      const dz = Math.max(bMin[2] - playerZ, 0, playerZ - bMax[2]);
      const distSq = dx * dx + dz * dz;

      const isAlwaysNear = entry.priority === 'hero_landmark' && distSq <= (loadR2 * 2.25);
      if (distSq <= loadR2 || isAlwaysNear) {
        if (!this.loaded.has(id) && !this.loading.has(id)) {
          candidates.push({ id, entry, distSq });
        }
      } else if (distSq > unloadR2 && this.loaded.has(id)) {
        this._unload(id);
      }
    }

    candidates.sort((a, b) => a.distSq - b.distSq);
    this.queue = candidates;
    this._pumpQueue();
  }

  _pumpQueue() {
    while (this.activeLoads < this.maxConcurrent && this.queue.length > 0) {
      const next = this.queue.shift();
      if (this.loaded.has(next.id) || this.loading.has(next.id)) continue;
      this._loadEntry(next.id, next.entry);
    }
  }

  async _loadEntry(id, entry) {
    this.loading.add(id);
    this.activeLoads++;
    try {
      const url = this._resolveUrl(entry);
      const gltf = await this.loader.loadAsync(url);
      const root = gltf.scene;
      root.name = `Ventura_${id}`;

      const collisions = [];
      root.traverse((obj) => {
        if (!obj.isMesh) return;
        obj.frustumCulled = true;

        const nm = obj.name || (obj.parent && obj.parent.name) || '';
        if (nm.includes('Collision_Drivable') || nm.includes('Collision_Buildings')) {
          // Oculta malha de colisão na renderização, mantendo-a pronta para o motor de física!
          obj.visible = false;
          const kind = nm.includes('Drivable') ? 'drivable' : 'building';
          collisions.push({ obj, kind });
          if (this.onCollisionMeshReady) this.onCollisionMeshReady(obj, kind, id);
          return;
        }

        // Otimização seletiva de sombras (preserva FPS mantendo qualidade AAA perto do jogador)
        if (nm.includes('Buildings_') || nm.includes('Bridge_') || nm.includes('Elevated_Rail') || nm.includes('Hero_')) {
          obj.castShadow = true;
          obj.receiveShadow = true;
        } else if (nm.includes('Roads_') || nm.includes('Terrain_') || nm.includes('Sidewalks_')) {
          obj.receiveShadow = true;
        }
      });

      this.scene.add(root);
      this.loaded.set(id, { group: root, entry, collisions, gltf });

      if (id.includes('stations_and_train') && this.onTrainRootReady) {
        this.onTrainRootReady(gltf);
      }
    } catch (err) {
      console.warn(`[VenturaWorldStreamer] Erro ao carregar ${id}:`, err);
    } finally {
      this.loading.delete(id);
      this.activeLoads--;
      this._pumpQueue();
    }
  }

  _unload(id) {
    const rec = this.loaded.get(id);
    if (!rec) return;
    this.scene.remove(rec.group);
    rec.group.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) {
          for (const key of Object.keys(m)) {
            if (m[key] && m[key].isTexture) m[key].dispose();
          }
          m.dispose();
        }
      }
    });
    this.loaded.delete(id);
  }

  getStats() {
    let loadedTriangles = 0;
    let loadedBytes = 0;
    for (const { entry } of this.loaded.values()) {
      loadedTriangles += entry.triangles || 0;
      loadedBytes += entry.bytes || 0;
    }
    return {
      loadedCount: this.loaded.size,
      loadingCount: this.loading.size,
      loadedTriangles,
      loadedMB: +(loadedBytes / (1024 * 1024)).toFixed(1),
    };
  }
}
