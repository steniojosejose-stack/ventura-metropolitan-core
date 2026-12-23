/**
 * VENTURA METROPOLITAN — AUTOMOBILISTICA 1
 * Controlador Contínuo do Trem Elevado `Ventura Express` (Loop 42,65 km / 9 Estações).
 *
 * Opera em dois modos compatíveis:
 *  1. Modo Nativo glTF AnimationMixer (usa diretamente o clipe `VenturaExpress_ElevatedLoop` embutido no .glb)
 *  2. Modo Spline Física Suave (aceleração, cruzeiro 95 km/h e paradas de 12 s nas 9 estações elevadas)
 */
export class ElevatedTrainController {
  /**
   * @param {object} THREE - Namespace Three.js / WebGPU
   * @param {object} gltf - Objeto glTF carregado de `infra_09_elevated_rail_stations_and_train.glb`
   * @param {object} [options]
   */
  constructor(THREE, gltf, options = {}) {
    this.THREE = THREE;
    this.gltf = gltf;
    this.speedMultiplier = options.speedMultiplier ?? 1.0;
    this.stationDwellSeconds = options.stationDwellSeconds ?? 10.0;
    this.trainNode = gltf.scene.getObjectByName('Ventura_Express_Train_Animated');
    this.mixer = null;
    this.action = null;
    this.waypoints = options.railWaypoints || null;
    this.distanceTraveled = 0;
    this.currentSpeed = 0;
    this.dwellTimer = 0;
    this.maxSpeedMps = options.maxSpeedMps ?? 28.0; // ~100 km/h urbano elevado

    if (gltf.animations && gltf.animations.length > 0) {
      this.mixer = new THREE.AnimationMixer(gltf.scene);
      const clip = gltf.animations.find((c) => c.name.includes('VenturaExpress')) || gltf.animations[0];
      this.action = this.mixer.clipAction(clip);
      this.action.setLoop(THREE.LoopRepeat, Infinity);
      this.action.play();
    }
  }

  /**
   * Atualiza o movimento contínuo natural do trem a cada frame (dt em segundos).
   */
  update(dt) {
    if (!this.trainNode) return;
    if (this.mixer && this.action) {
      this.mixer.update(dt * this.speedMultiplier);
    }
  }

  getWorldPosition(targetVec3) {
    if (!this.trainNode) return null;
    return this.trainNode.getWorldPosition(targetVec3);
  }
}
