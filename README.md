# REA-3D

**Reverse Engineering Architecture 3D** — metodologia aberta para reconstrução de objetos físicos a partir de evidências visuais e documentais, assistida por IA.

## Estado: v0.1.0

A primeira versão entrega o protocolo REA-3D, um prompt reutilizável e uma CLI Python para registrar e validar projetos. Não inclui ainda um motor de fotogrametria, geração de malhas, CAD, cinemática, renderização ou análise automática de fotografias.

## Comece pelo prompt

Copie [prompts/REA-3D-MASTER.md](prompts/REA-3D-MASTER.md) para um chat ou agente de IA e forneça fotografias e a finalidade da reconstrução. Um agente com ferramentas pode executar as etapas; um chat sem ferramentas deve limitar suas afirmações à análise que realmente consegue realizar.

## CLI

Python 3.10+; nenhuma dependência externa em tempo de execução.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
rea3d init meu-projeto --name "Meu objeto"
rea3d validate meu-projeto/project.json
rea3d report meu-projeto/project.json
rea3d validate examples/nimbo-110/project.json
```

No Windows, use `.venv\Scripts\activate` para ativar o ambiente.

## Documentação

- [Metodologia e arquitetura](docs/methodology.md)
- [Guia de captura](docs/photography-guide.md)
- [Confiança e escala](docs/confidence-system.md)
- [Roadmap](docs/roadmap.md)
- [Estudo de caso Nimbo 110](examples/nimbo-110/README.md)
- [Contrato de dados](schemas/project.schema.json)

## Testes

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```

A licença MIT aplica-se ao código e documentação original do projeto. Recursos de terceiros mantêm suas próprias licenças. Fotografias privadas e modelos de terceiros não estão incluídos.
