import React from 'react';
import styled from 'styled-components';

const Home = () => {
  return (
    <HomeContainer>
      <h1>Welcome to Our Landing Page</h1>
      <p>This is a modern landing page with login functionality.</p>
    </HomeContainer>
  );
};

const HomeContainer = styled.div`
  display: flex;
  justify-content: center;
  align-items: center;
  height: calc(100vh - 64px);
  text-align: center;
`;

export default Home;