# Validación de esta entrega

La ejecución completa y cinco tests han pasado antes de empaquetar el módulo.

- Se verifican 3072 estados activos del circuito físico, incluidos ambos valores iniciales del flag.
- Los tres bloques reproducen 220, 288 y 468 CNOT bajo la convención declarada.
- Se valida la fase del iterador de Grover y se detecta un defecto de fase deliberado.
- TT198 y FPRM se contrastan con simulación física completa y superposiciones complejas.
- Se contrastan los momentos de medición con enumeración racional independiente.
- Los 15 QPY exportados se vuelven a cargar y comparar.
- Se verifican los checksums y la integridad del ZIP de resultados.
- Los 41 archivos controlados del núcleo anterior permanecen intactos.

Tiempo de la ejecución completa en la máquina de validación: 6.8 segundos.

El detalle de versiones y hashes está en VALIDATION.json y reference_results/run_manifest.json.
