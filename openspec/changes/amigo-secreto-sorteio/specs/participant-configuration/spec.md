## Purpose

Permite gerenciar a lista de participantes e seus contatos em um cadastro centralizado, mantendo os dados persistidos para a operação do sorteio e para a confirmação posterior dos resultados.

## ADDED Requirements

### Requirement: Admin can configure participant list
The system SHALL allow an authenticated admin user to create, edit, and remove participant records containing at least a display name and a phone number.

#### Scenario: Save a participant
- **WHEN** an admin submits a valid name and a valid phone number
- **THEN** the system SHALL persist the participant in the configured JSON storage and show the updated list in the admin screen

#### Scenario: Reject invalid phone input
- **WHEN** an admin submits a phone value that is empty, malformed, or duplicated for the same contact
- **THEN** the system SHALL reject the save and inform the user which validation rule failed

#### Scenario: Load existing participant list
- **WHEN** the JSON file with registered participants already exists
- **THEN** the system SHALL load the stored records and present them to the admin before drawing

### Requirement: Admin access is required for configuration
The system SHALL require a login before exposing participant configuration screens and operations that modify the participant list.

#### Scenario: Protected configuration screen
- **WHEN** a non-authenticated user attempts to open the configuration screen
- **THEN** the system SHALL redirect to the login page or deny access until valid credentials are supplied

### Requirement: Participant information is stored safely
The system SHALL retain participant data in a local JSON file so the list remains reusable across draw runs without requiring a database.

#### Scenario: Persist list after update
- **WHEN** the admin changes the participant list
- **THEN** the system SHALL rewrite the JSON file with the latest data and preserve the data format expected by the draw logic
