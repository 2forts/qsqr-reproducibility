# Recursos del TT198 de 38 T de la figura

Interpretación de las cajas: logical_and = RCCX seguido de S-dagger sobre target limpio; uncompute_prep = H, medida, CZ condicionado al resultado 1, reset. La figura aporta el cableado; estas definiciones internas quedan explícitas en el código.

| Métrica | TT198 original | TT198 de la figura |
|---|---:|---:|
| Qubits | 10 | 10 |
| CNOT, peor rama | 87 | 49 |
| T-count | 84 | 38 |
| T-depth por dependencias | 35 | 23 |
| Profundidad nativa por dependencias | 125 | 100 |
| Medidas intermedias explícitas | 0 | 4 |
| Resets | 0 | 4 |
| CNOT mapeados, media ± s | 175.65 ± 3.65 | 147.58 ± 11.00 |
| Profundidad mapeada, media ± s | 196.68 ± 6.86 | 165.98 ± 16.09 |
| SWAP de routing, media ± s | 29.55 ± 1.22 | 32.86 ± 3.67 |

Las dos medias se obtienen con las mismas 100 semillas 0..99, nivel 1 y grafo Brisbane histórico de 127 qubits. Los CNOT lógicos usan nivel 0. No se incluye latencia real de medida/control clásico y no se ejecutó hardware ni ruido.

Los CNOT de la nueva versión varían entre 45 y 49 según las cuatro correcciones CZ. Se reporta 49 como máximo; la media ideal es 47. Cada resultado de medida tiene probabilidad 1/2, independiente del estado de entrada, y las 16 ramas conjuntas tienen probabilidad 1/16. Los datos brutos incluyen tanto extremos como medias sobre los resultados ideales.

Desglose: 15 CNOT explícitos + 6 AND × 3 CNOT + 2 Toffoli × 6 CNOT + 4 CZ condicionales × 1 CNOT = 49. T-count: 6 × 4 + 2 × 7 = 38.

La verificación exacta de los 16 operadores de Kraus sobre las 64 columnas de entrada demuestra la misma isometría lógica de TT198, incluyendo fases y limpieza de auxiliares, para cualquier superposición de las seis entradas. Se repite sobre el QPY cargado y la expansión Clifford+T.

Los SWAP de las ramas de if_else también se cuentan. Un count_ops() únicamente del nivel exterior los omite y no debe usarse para completar la tabla de esta versión.

Las barreras de dibujo y la identidad final se omiten en la compilación, como en el benchmark original. A1, oculto como hilo inactivo en la figura, se conserva para mantener la interfaz de diez qubits.
