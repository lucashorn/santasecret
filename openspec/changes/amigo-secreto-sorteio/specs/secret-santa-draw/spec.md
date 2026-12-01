## Purpose

Define como o sistema usa a lista de participantes para gerar um sorteio válido de amigo secreto, garantindo que cada pessoa receba exatamente um destinatário diferente e sem auto-associação.

## ADDED Requirements

### Requirement: Generate valid secret-santa pairings
The system SHALL generate a valid set of pairings from the stored participant list, ensuring each participant receives exactly one different recipient and no one is assigned to themselves.

#### Scenario: Successful draw
- **WHEN** the participant list contains at least two valid entries
- **THEN** the system SHALL create a pairing map where each participant is assigned to one distinct recipient different from themselves

#### Scenario: Reject insufficient participants
- **WHEN** the participant list has fewer than two valid entries
- **THEN** the system SHALL refuse to execute the draw and inform the admin that a valid drawing requires at least two participants

#### Scenario: Avoid invalid self-match
- **WHEN** the algorithm computes a candidate assignment
- **THEN** the system SHALL discard any pairing that would assign a participant to themselves and retry until a valid result is found

### Requirement: Persist and expose draw result
The system SHALL save the draw result in an output file and expose the assignment data so the admin can review or reuse it in the dispatch step.

#### Scenario: Save final assignment
- **WHEN** the draw is completed successfully
- **THEN** the system SHALL write the resulting mappings to a file and make them available for sending messages

### Requirement: Repeatable randomization
The system SHALL randomize the pairing generation so each execution produces a different valid assignment within the same participant set, without violating the no-self-match rule.

#### Scenario: Different execution produces different result
- **WHEN** the admin runs a new draw after the same participants are configured
- **THEN** the system SHALL generate a different valid pairing order when the randomization is re-applied and the set remains unchanged
