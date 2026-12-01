## Purpose

Controla a automação do envio de mensagens de amigo secreto pelo WhatsApp, fazendo a interação via navegador real com delays aleatórios e fallback para contatos locais ou envio direto ao próprio número quando a rede de contatos não fornece o destino esperado.

## ADDED Requirements

### Requirement: Send a message to each assigned contact
The system SHALL iterate through the final draw assignments and deliver a WhatsApp message to each assigned recipient using the browser automation flow.

#### Scenario: Dispatch all matches
- **WHEN** the admin triggers the sending process after a valid draw exists
- **THEN** the system SHALL open the appropriate WhatsApp flow for each pairing and send the message to the recipient contact for that assignment

#### Scenario: Missing contact match
- **WHEN** the contact lookup cannot find the target number in the device contact list
- **THEN** the system SHALL fall back to a supported manual or direct route and continue the dispatch without aborting the whole batch

### Requirement: Delay between messages is randomized
The system SHALL introduce random delays between outgoing messages to mimic natural user behavior and reduce the chance of detection or blocking by the platform.

#### Scenario: Delay before each send
- **WHEN** the loop is dispatching multiple messages
- **THEN** the system SHALL wait for a random duration between 20 seconds and 90 seconds before sending the next message

### Requirement: Keep the workflow resilient
The system SHALL continue processing the batch even if one contact is missing or a specific WhatsApp interaction is temporarily unavailable, while recording the outcome for review.

#### Scenario: One failed contact does not stop the rest
- **WHEN** a single message operation fails because the recipient cannot be found or the contact is unavailable
- **THEN** the system SHALL log the failure, continue with remaining matches, and allow the admin to retry that contact later
