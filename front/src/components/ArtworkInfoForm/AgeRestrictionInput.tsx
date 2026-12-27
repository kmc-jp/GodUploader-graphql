import React from "react";
import { Col, Form, Row } from "react-bootstrap";
import { useFormContext } from "react-hook-form";

import { ArtworkInformationValues } from "../../forms/artworkInformation";

export const AgeRestrictionInput: React.FC = () => {
  const { register } = useFormContext<ArtworkInformationValues>();

  return (
    <Form.Group as={Row}>
      <Col sm={2}>
        年齢制限 <span className="text-danger">(必須)</span>
      </Col>
      <Col sm={10}>
        <Form.Check
          inline
          type="radio"
          required
          id="age_restriction_safe"
          label="全年齢"
          value="SAFE"
          {...register("ageRestriction")}
        />
        <Form.Check
          inline
          type="radio"
          required
          id="age_restriction_r_18"
          label="R-18"
          value="R-18"
          {...register("ageRestriction")}
        />
        <Form.Check
          inline
          type="radio"
          required
          id="age_restriction_r_18g"
          label="R-18G"
          value="R-18G"
          {...register("ageRestriction")}
        />
      </Col>
    </Form.Group>
  );
};
