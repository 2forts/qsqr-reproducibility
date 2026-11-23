# M7: estimacion coherente de la media

Estado: COMPLETE

Dominio comun: A uniforme en 0..63. El circuito TT198 sigue siendo de seis bits.
Objetivo exacto: E[floor(sqrt(A))] = 77/16 = 4.8125.
Lectura: P(F=1) = E[g(A)]/8. El error aritmetico se calcula con fracciones exactas.

| Implementacion | Media | Error absoluto | Qubits del bloque | CNOT del bloque | Profundidad |
|---|---:|---:|---:|---:|---:|
| TT198 | 4.8125 | 0.0000 | 14 | 220 | 405 |
| Exact FPRM | 4.8125 | 0.0000 | 14 | 288 | 713 |
| Sajadimanesh reimplementation (n=8) | 5.0000 | 0.1875 | 25 | 468 | 600 |

## Interpretacion de los recuentos

El bloque contiene la preparacion de las entradas y selectores, el circuito aritmetico,
la operacion de lectura y el inverso del circuito aritmetico.
Se cuentan dos llamadas aritmeticas. Las tres compilaciones usan el mismo flujo de nivel 0
y la base rz, sx, x, cx, sin placement ni routing.
Estos recuentos no son el coste total de un algoritmo completo de estimacion de amplitudes.

## Estimacion mediante lecturas ideales

Para N lecturas independientes y K resultados F=1, el estimador es 8*K/N.
sampling_predictions.csv proporciona sus momentos binomiales exactos para N=64,256,1024,4096.
El sesgo aritmetico nulo no elimina la incertidumbre de medicion con un numero finito de lecturas.
Las predicciones son analiticas; no son mediciones de hardware ni simulaciones de ruido.

## Validacion

- Las 64 entradas se contrastan con los circuitos existentes.
- Se verifica la isometria fisica completa en sus 1024 entradas logicas activas.
- Los auxiliares aritmeticos y los bits de extension por ceros quedan restaurados.
- La simulacion compacta es exacta en el subespacio certificado, no una aproximacion de memoria.
- TT198 y FPRM se contrastan tambien con statevectors completos de 14 qubits.
- Se ensayan superposiciones complejas y se conserva la fase canonica del iterador de Grover.
- Los QPY exportados se vuelven a cargar y contrastar.

## Alcance

TT198 conserva esta media bajo la distribucion uniforme especificada.
Sus salidas individuales siguen siendo aproximadas y los estados completos de las
distintas implementaciones no se declaran identicos.
No se incluyen ruido, ejecucion fisica ni una demostracion de ventaja cuantica.
Los datos del diseno previo pertenecen a nuestra reimplementacion funcional documentada.
