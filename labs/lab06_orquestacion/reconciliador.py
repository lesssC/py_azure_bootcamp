"""Laboratorio 06: bucle de reconciliación (modelo declarativo de orquestación).

Kubernetes, Azure Resource Manager (Bicep) y Terraform comparten la misma idea:
el usuario declara un ESTADO DESEADO y un controlador compara periódicamente
con el ESTADO OBSERVADO y ejecuta acciones hasta que ambos coinciden.

Este módulo modela ese controlador para réplicas de servicios y muestra
la diferencia con la orquestación imperativa (lista de comandos).

Ejecutar: python reconciliador.py
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Cluster:
    """Estado observado: réplicas en ejecución por servicio e imagen."""
    replicas: dict[str, list[str]] = field(default_factory=dict)  # servicio -> [imagen, ...]
    eventos: list[str] = field(default_factory=list)

    def crear(self, servicio: str, imagen: str) -> None:
        self.replicas.setdefault(servicio, []).append(imagen)
        self.eventos.append(f"crear {servicio} ({imagen})")

    def eliminar(self, servicio: str, indice: int = -1) -> None:
        imagen = self.replicas[servicio].pop(indice)
        self.eventos.append(f"eliminar {servicio} ({imagen})")
        if not self.replicas[servicio]:
            del self.replicas[servicio]

    def fallar(self, servicio: str) -> None:
        """Simula la caída de una réplica (nodo perdido, OOMKilled, etc.)."""
        self.replicas[servicio].pop()
        self.eventos.append(f"FALLO {servicio}")


@dataclass(frozen=True)
class Especificacion:
    servicio: str
    imagen: str
    replicas: int


def diferencia(deseado: list[Especificacion], cluster: Cluster) -> list[tuple[str, str, str]]:
    """Calcula el plan (como `terraform plan` o `kubectl diff`)."""
    plan: list[tuple[str, str, str]] = []
    deseados = {e.servicio: e for e in deseado}
    for servicio, imagenes in cluster.replicas.items():
        if servicio not in deseados:
            plan += [("eliminar", servicio, img) for img in imagenes]
    for espec in deseado:
        actuales = cluster.replicas.get(espec.servicio, [])
        obsoletas = [img for img in actuales if img != espec.imagen]
        vigentes = len(actuales) - len(obsoletas)
        # Primero se crean las réplicas nuevas y luego se retiran las obsoletas
        # (estrategia "surge"): el servicio nunca queda sin réplicas durante una actualización.
        if vigentes < espec.replicas:
            plan += [("crear", espec.servicio, espec.imagen)] * (espec.replicas - vigentes)
        plan += [("eliminar", espec.servicio, img) for img in obsoletas]
        if vigentes > espec.replicas:
            plan += [("eliminar", espec.servicio, espec.imagen)] * (vigentes - espec.replicas)
    return plan


def reconciliar(deseado: list[Especificacion], cluster: Cluster, max_iteraciones: int = 10) -> int:
    """Aplica el plan hasta converger. Devuelve el número de acciones ejecutadas."""
    acciones = 0
    for _ in range(max_iteraciones):
        plan = diferencia(deseado, cluster)
        if not plan:
            return acciones
        for accion, servicio, imagen in plan:
            if accion == "crear":
                cluster.crear(servicio, imagen)
            else:
                cluster.eliminar(servicio, cluster.replicas[servicio].index(imagen))
            acciones += 1
    raise RuntimeError("El estado no convergió.")


def main() -> None:
    deseado = [
        Especificacion("kiosco", "chambaya:1.0", 3),
        Especificacion("exporter", "exporter:1.0", 1),
    ]
    cluster = Cluster()
    print("Plan inicial:", diferencia(deseado, cluster))
    reconciliar(deseado, cluster)
    print("Estado:", cluster.replicas)

    cluster.fallar("kiosco")
    print("Tras un fallo, plan:", diferencia(deseado, cluster))
    reconciliar(deseado, cluster)

    deseado[0] = Especificacion("kiosco", "chambaya:1.1", 3)  # despliegue de nueva versión
    print("Actualización, plan:", diferencia(deseado, cluster))
    reconciliar(deseado, cluster)
    print("Estado final:", cluster.replicas)
    print("Eventos:", *cluster.eventos, sep="\n  ")


if __name__ == "__main__":
    main()
