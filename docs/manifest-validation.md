# Contrato de validação do manifesto

O comando `rea3d validate` lê o manifesto JSON. A inspeção de fotos fica em [Vision](vision.md). Nenhum desses comandos certifica medições ou calibra instrumentos.

## Validação em duas camadas

1. [JSON Schema Draft 2020-12](../schemas/project.schema.json) é normativo para tipos, campos obrigatórios, valores permitidos e condições estruturais. A CLI replica essas regras sem dependência de execução; testes de paridade usam `jsonschema` como dependência opcional de teste.
2. A CLI é normativa para as regras semânticas entre registros: IDs únicos em todo o manifesto, referências de evidência e de parentesco, ausência de ciclos, vínculo com medições e consistência do controle de calibração. JSON Schema sozinho não valida essas relações arbitrárias. Para validação completa de metadados use `rea3d validate project.json`.

A leitura da CLI rejeita JSON malformado, chaves repetidas, números não finitos e estruturas excessivamente aninhadas, retornando código 1 e diagnóstico. Campos adicionais continuam permitidos para anotações, mas não são interpretados como validação.

## Dimensões

`value` e `unit` são sempre obrigatórios. Valores numéricos devem ser positivos e finitos, com unidade `mm` ou `relative`; `unknown` exige `value: null`. Uma dimensão desconhecida pode usar `unit: null` ou declarar a unidade esperada sem valor. Um projeto relativo não pode declarar valores numéricos em mm.

## Calibração declarada

`scale: calibrated` exige um objeto `calibration`. Exemplo inteiramente **sintético**, não medido:

```json
{
  "scope": "Largura da face frontal apenas",
  "dimension_id": "d1",
  "measurement_evidence_id": "e1",
  "method": "Medição direta com régua",
  "uncertainty_mm": 0.5,
  "verification": {
    "evidence_id": "e2",
    "method": "Medição independente com paquímetro",
    "reviewer": "Identificador do revisor",
    "value_mm": 100.2,
    "uncertainty_mm": 0.1,
    "max_deviation_mm": 0.5
  }
}
```

- A dimensão d1 deve ter valor numérico em mm, confiança `observed` ou `documented` e referências a e1 e e2.
- e1 e e2 devem ser evidências `measurement`, ter IDs e fontes declaradas distintos. Fonte deve identificar o registro efetivo; dois rótulos não provam independência.
- Informe método, escopo, incertezas positivas (em mm, com interpretação e condições documentadas na fonte), revisão e limite de discrepância previamente justificado.
- A CLI compara o valor da dimensão e o valor de controle: |valor - controle| ≤ limite declarado. No exemplo, com âncora 100 mm, a diferença é 0,2 mm. Esse teste de consistência não é análise de propagação de incerteza nem teste de tolerância industrial.
- O revisor e a independência são declarações rastreáveis, não verificados pela CLI. O escopo deve restringir o uso da calibração. Não extrapole automaticamente para outras vistas, componentes ou profundidades.

## Compatibilidade

O campo `schema_version: "1.0"` permanece para não alterar manifestos relativos existentes conformes. Desde a versão 0.1.1, manifestos antigos que omitiam campos obrigatórios ou declaravam `calibrated` apenas por uma evidência de medição devem ser corrigidos. Sem controle e incerteza verificáveis, use `relative` e retire valores absolutos não sustentados; não invente registros para passar na CLI. O armazenamento de múltiplas calibrações locais/globais, transformações e covariâncias fica para uma evolução versionada.

## Execução

```sh
python -m pip install -e ".[test]"
python -m unittest discover -s tests -v
rea3d validate examples/nimbo-110/project.json
rea3d report examples/nimbo-110/project.json
```
