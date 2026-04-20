/** Subset of orders from test_data/orders.json for local UI demos. */

export type SampleOrder = {
  order_id: string;
  patient_id: string;
  hcpcs_code: string;
  description: string;
  diagnosis_codes: string[];
  provider_npi: string;
  date_of_service: string;
};

export const SAMPLE_ORDERS: SampleOrder[] = [
  {
    order_id: "O-9001",
    patient_id: "P-1001",
    hcpcs_code: "E0601",
    description: "CPAP device",
    diagnosis_codes: ["G47.33"],
    provider_npi: "1234567890",
    date_of_service: "2026-04-10",
  },
  {
    order_id: "O-9003",
    patient_id: "P-1003",
    hcpcs_code: "K0856",
    description: "Group 3 power wheelchair, multiple power options",
    diagnosis_codes: ["M54.5"],
    provider_npi: "9876543210",
    date_of_service: "2026-04-12",
  },
  {
    order_id: "O-9005",
    patient_id: "P-1005",
    hcpcs_code: "E0601",
    description: "CPAP device",
    diagnosis_codes: ["R06.02"],
    provider_npi: "0000000000",
    date_of_service: "2026-04-14",
  },
];
