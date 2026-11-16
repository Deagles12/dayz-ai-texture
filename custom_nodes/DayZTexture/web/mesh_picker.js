import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";

app.registerExtension({
  name: "DayZ.TextureMeshPicker",
  beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== "DayZTextureMeshInput") return;
    const onCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function (...args) {
      const result = onCreated?.apply(this, args);
      const mesh = this.widgets.find((widget) => widget.name === "mesh");
      const picker = document.createElement("input");
      picker.type = "file";
      picker.accept = ".glb,.obj";
      picker.addEventListener("change", async () => {
        const file = picker.files?.[0];
        if (!file) return;
        try {
          const body = new FormData();
          body.append("image", file);
          body.append("type", "input");
          const response = await api.fetchApi("/upload/image", { method: "POST", body });
          if (!response.ok) throw new Error(`Upload failed (${response.status})`);
          const { name, subfolder } = await response.json();
          const value = subfolder ? `${subfolder}/${name}` : name;
          if (!mesh.options.values.includes(value)) mesh.options.values.push(value);
          mesh.value = value;
          mesh.callback?.(value);
          this.setDirtyCanvas(true, true);
        } catch (error) {
          alert(error.message);
        }
      });
      const button = this.addWidget("button", "Choose GLB / OBJ", "", () => {
        picker.value = "";
        picker.click();
      });
      button.options.serialize = false;
      return result;
    };
  },
});
