/**
 * VENTURA METROPOLITAN — AUTOMOBILISTICA 1
 * Sistema Atmosférico e Iluminação Inspirada em Ventura Bay (Não-destrutivo / WebGPU & WebGL2).
 *
 * Presets cinematográficos:
 *  - `ventura_night` : Noite urbana úmida cinematográfica (céu índigo profundo, asfalto molhado reflexivo, néon/sódio)
 *  - `sunset`        : Pôr do sol californiano dourado-magenta sobre a Baía de Ventura
 *  - `dawn`          : Amanhecer costeiro azul-âmbar com névoa suave
 *  - `rain`          : Chuva noturna com reflexos intensos de néon no asfalto
 *  - `overcast`      : Céu nublado costeiro com visibilidade atmosférica moderada
 */
export const VENTURA_PRESETS = {
  ventura_night: {
    skyHex: 0x060b16,
    fogHex: 0x091324,
    fogDensity: 0.00018,
    sunHex: 0x3b63a8,
    sunIntensity: 0.55,
    sunPos: [-1200, 950, -1400],
    hemiSky: 0x162a4d,
    hemiGround: 0x1e140c,
    hemiIntensity: 0.65,
    exposure: 1.18,
    wetRoughnessScale: 0.55,
  },
  rain: {
    skyHex: 0x050811,
    fogHex: 0x0b1524,
    fogDensity: 0.00032,
    sunHex: 0x2a4870,
    sunIntensity: 0.35,
    sunPos: [-900, 1200, -1100],
    hemiSky: 0x122238,
    hemiGround: 0x101820,
    hemiIntensity: 0.55,
    exposure: 1.25,
    wetRoughnessScale: 0.25,
  },
  sunset: {
    skyHex: 0x26162d,
    fogHex: 0x5c2e42,
    fogDensity: 0.00015,
    sunHex: 0xff823a,
    sunIntensity: 2.4,
    sunPos: [-2800, 420, 1600],
    hemiSky: 0xff9b6a,
    hemiGround: 0x241d2e,
    hemiIntensity: 0.85,
    exposure: 1.08,
    wetRoughnessScale: 0.75,
  },
  dawn: {
    skyHex: 0x1a2642,
    fogHex: 0x45587a,
    fogDensity: 0.00020,
    sunHex: 0xffc088,
    sunIntensity: 1.65,
    sunPos: [2600, 380, -900],
    hemiSky: 0x89a9d8,
    hemiGround: 0x28232c,
    hemiIntensity: 0.80,
    exposure: 1.05,
    wetRoughnessScale: 0.68,
  },
  overcast: {
    skyHex: 0x465260,
    fogHex: 0x546272,
    fogDensity: 0.00024,
    sunHex: 0xcbd6e2,
    sunIntensity: 1.1,
    sunPos: [600, 1800, 500],
    hemiSky: 0x9aa9b8,
    hemiGround: 0x3b3f44,
    hemiIntensity: 0.95,
    exposure: 1.0,
    wetRoughnessScale: 0.80,
  },
};

export class VenturaAtmosphere {
  constructor(THREE, scene, renderer = null) {
    this.THREE = THREE;
    this.scene = scene;
    this.renderer = renderer;
    this.sunLight = null;
    this.hemiLight = null;
    this.currentPreset = 'ventura_night';
  }

  /**
   * Cria luzes apenas se o motor ainda não possuir iluminação própria dedicada.
   */
  attachLights() {
    const { THREE, scene } = this;
    if (!this.hemiLight) {
      this.hemiLight = new THREE.HemisphereLight(0x162a4d, 0x1e140c, 0.65);
      this.hemiLight.name = 'Ventura_HemiLight';
      scene.add(this.hemiLight);
    }
    if (!this.sunLight) {
      this.sunLight = new THREE.DirectionalLight(0x3b63a8, 0.55);
      this.sunLight.name = 'Ventura_MoonSunLight';
      this.sunLight.castShadow = true;
      this.sunLight.shadow.mapSize.set(2048, 2048);
      scene.add(this.sunLight);
    }
  }

  applyPreset(name = 'ventura_night') {
    const p = VENTURA_PRESETS[name] || VENTURA_PRESETS.ventura_night;
    this.currentPreset = name;
    const { THREE, scene } = this;
    scene.background = new THREE.Color(p.skyHex);
    scene.fog = new THREE.FogExp2(p.fogHex, p.fogDensity);
    if (this.hemiLight) {
      this.hemiLight.color.setHex(p.hemiSky);
      this.hemiLight.groundColor.setHex(p.hemiGround);
      this.hemiLight.intensity = p.hemiIntensity;
    }
    if (this.sunLight) {
      this.sunLight.color.setHex(p.sunHex);
      this.sunLight.intensity = p.sunIntensity;
      this.sunLight.position.set(...p.sunPos);
    }
    if (this.renderer && 'toneMappingExposure' in this.renderer) {
      this.renderer.toneMappingExposure = p.exposure;
    }
    // Ajusta rugosidade do asfalto para reflexos molhados de chuva/noite Ventura Bay
    scene.traverse((obj) => {
      if (!obj.isMesh || !obj.material) return;
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const m of mats) {
        if (m.name && m.name.startsWith('road_')) {
          if (m.userData._baseRough === undefined) m.userData._baseRough = m.roughness;
          m.roughness = Math.max(0.08, m.userData._baseRough * p.wetRoughnessScale);
        }
      }
    });
  }
}
